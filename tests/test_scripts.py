import csv
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run(
        [sys.executable, *map(str, args)],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


class AnalyzeGscTests(unittest.TestCase):
    def write_csv(self, directory, name, rows):
        path = Path(directory) / name
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle, fieldnames=["Query", "Page", "Clicks", "Impressions", "CTR", "Position"]
            )
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_diagnostics_and_hidden_queries(self):
        with tempfile.TemporaryDirectory() as directory:
            current = self.write_csv(
                directory,
                "current.csv",
                [
                    {"Query": "alpha", "Page": "https://example.com/a", "Clicks": 10, "Impressions": 500, "CTR": "2%", "Position": 9},
                    {"Query": "alpha", "Page": "https://example.com/b", "Clicks": 8, "Impressions": 400, "CTR": "2%", "Position": 11},
                    {"Query": "beta", "Page": "https://example.com/c", "Clicks": 1, "Impressions": 300, "CTR": "0.33%", "Position": 12},
                ],
            )
            previous = self.write_csv(
                directory,
                "previous.csv",
                [
                    {"Query": "gone", "Page": "https://example.com/gone", "Clicks": 20, "Impressions": 1000, "CTR": "2%", "Position": 5},
                    {"Query": "alpha", "Page": "https://example.com/a", "Clicks": 9, "Impressions": 450, "CTR": "2%", "Position": 10},
                ],
            )
            result = run(
                ROOT / "scripts/analyze-gsc.py",
                current,
                "--previous",
                previous,
                "--current-total-clicks",
                25,
                "--current-total-impressions",
                1500,
                "--json",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(len(data["quick_wins_position_8_20"]), 3)
            self.assertEqual(data["possible_query_cannibalization"][0]["query"], "alpha")
            self.assertEqual(data["lost_or_collapsed_queries"][0]["query"], "gone")
            self.assertEqual(data["hidden_queries"]["hidden_clicks"], 6)
            self.assertEqual(data["hidden_queries"]["hidden_impressions"], 300)
            self.assertTrue(data["hidden_queries"]["available"])

    def test_hidden_queries_rejects_mismatched_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            current = self.write_csv(
                directory,
                "current.csv",
                [
                    {"Query": "alpha", "Page": "https://example.com/a", "Clicks": 10, "Impressions": 500, "CTR": "2%", "Position": 9}
                ],
            )
            result = run(
                ROOT / "scripts/analyze-gsc.py",
                current,
                "--current-total-clicks",
                5,
                "--json",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertFalse(data["hidden_queries"]["available"])


class AuditPagesTests(unittest.TestCase):
    def test_local_html_findings_snapshot_and_diff(self):
        html = """<!doctype html><html><head>
        <title>Guide</title><meta name="description" content="A useful guide">
        <link rel="canonical" href="https://example.com/guide">
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":"Visible question?"}]}</script>
        </head><body><h1>Guide</h1><h2>Visible question?</h2>
        <p>This page contains a direct, self-contained answer with enough visible text for a reader to verify the claim without executing JavaScript. It names the applicable scope, the limitation, and the next step in plain language.</p>
        <ul><li>First step</li><li>Second step</li></ul>
        <a href="/other">Other</a> <a href="https://schema.org/">Source</a>
        </body></html>"""
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "guide.html"
            snapshot = Path(directory) / "snapshot.json"
            page.write_text(html, encoding="utf-8")
            result = run(
                ROOT / "scripts/audit-pages.py",
                "--file",
                page,
                "--base-url",
                "https://example.com/guide",
                "--snapshot-out",
                snapshot,
                "--json",
                "--strict",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertIsNone(data["summary"]["score"])
            self.assertEqual(data["findings"], [])
            self.assertEqual(data["pages"][0]["answer_readiness_signals"]["question_headings"], ["Visible question?"])

            changed = html.replace("<title>Guide</title>", "<title>Changed</title>")
            page.write_text(changed, encoding="utf-8")
            result = run(
                ROOT / "scripts/audit-pages.py",
                "--file",
                page,
                "--base-url",
                "https://example.com/guide",
                "--diff",
                snapshot,
                "--json",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            diff = json.loads(result.stdout)["diff"]
            self.assertIn("title", diff["changed_pages"][0]["changed_fields"])

    def test_invalid_schema_and_hidden_faq_fail_strict(self):
        html = """<html><head><title>Bad</title>
        <link rel="canonical" href="https://example.com/bad">
        <script type="application/ld+json">{"@type":"FAQPage",}</script>
        </head><body><h1>Bad</h1><p>Short.</p></body></html>"""
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "bad.html"
            page.write_text(html, encoding="utf-8")
            result = run(
                ROOT / "scripts/audit-pages.py",
                "--file",
                page,
                "--base-url",
                "https://example.com/bad",
                "--json",
                "--strict",
            )
            self.assertEqual(result.returncode, 3, result.stderr)
            codes = {item["code"] for item in json.loads(result.stdout)["findings"]}
            self.assertIn("invalid-json-ld", codes)
            self.assertIn("thin-or-js-shell", codes)


class CrawlerScriptTests(unittest.TestCase):
    def test_json_and_strict_exit_codes(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/robots.txt":
                    body = b"User-agent: *\nAllow: /\n"
                    self.send_response(200)
                elif self.path == "/sitemap.xml":
                    body = b"<urlset></urlset>"
                    self.send_response(200)
                else:
                    body = b"blocked"
                    self.send_response(403)
                    self.send_header("cf-mitigated", "challenge")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            result = subprocess.run(
                [str(ROOT / "scripts/check-crawlers.sh"), "--json", "--strict", base],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(result.returncode, 3, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["completed"], 24)
            self.assertGreater(data["soft_warnings"], 0)
            self.assertTrue(any(row["status"] == 403 for row in data["rows"]))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()


class AuditPagesProxyTests(unittest.TestCase):
    def test_proxy_env_skips_fake_ip_private_check(self):
        import importlib.util, os
        spec = importlib.util.spec_from_file_location(
            "audit_pages", ROOT / "scripts/audit-pages.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        old = os.environ.get("https_proxy")
        os.environ["https_proxy"] = "http://proxy.invalid:3128"
        try:
            # Must not raise even though local DNS may return fake-IP answers.
            module.validate_url("https://fast520.store/", allow_private=False)
        finally:
            if old is None:
                os.environ.pop("https_proxy", None)
            else:
                os.environ["https_proxy"] = old


class AnalyzeGscChineseHeaderTests(unittest.TestCase):
    def test_gsc_chinese_export_headers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "查询数.csv"
            path.write_text(
                "热门查询,点击次数,展示,点击率,排名\n"
                "gpt redeem,1,8,12.5%,6.88\n",
                encoding="utf-8",
            )
            result = run(ROOT / "scripts/analyze-gsc.py", path, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('"impressions": 8', result.stdout)
