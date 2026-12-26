#!/usr/bin/env python3
"""Audit public HTML pages without producing a synthetic SEO/GEO score.

The tool checks observable page evidence: title, description, headings,
canonical/hreflang declarations, robots meta, JSON-LD validity and visible
FAQ parity, internal-link structure, and a small set of answer-readiness
signals. Signals are reported as evidence, not converted into a ranking or
citation prediction.

Examples:
  ./scripts/audit-pages.py https://example.com/ https://example.com/guide
  ./scripts/audit-pages.py --file page.html --base-url https://example.com/guide
  ./scripts/audit-pages.py --sitemap https://example.com/sitemap.xml --max-pages 50 --json
  ./scripts/audit-pages.py https://example.com/ --snapshot-out snapshot.json
  ./scripts/audit-pages.py https://example.com/ --diff snapshot.json --strict
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

MAX_BYTES = 5 * 1024 * 1024
USER_AGENT = "geo-seo-playbook-audit/1.0 (+https://github.com/timmy2048/geo-seo-skill)"


class AuditError(Exception):
    pass


def is_private_host(hostname: str) -> bool:
    if hostname.lower() in {"localhost"} or hostname.lower().endswith(".local"):
        return True
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(hostname, None)}
    except socket.gaierror as exc:
        raise AuditError(f"DNS lookup failed for {hostname}: {exc}") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            return True
    return False


def validate_url(url: str, allow_private: bool) -> urllib.parse.ParseResult:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise AuditError(f"only absolute http/https URLs are supported: {url}")
    # Behind an HTTP(S) proxy the proxy resolves DNS; local resolution may
    # return fake-IP answers (e.g. 198.18.0.0/15) that say nothing about the
    # real host, so the private-host check would false-positive on public
    # sites. Only apply it to direct connections.
    proxied = bool(
        os.environ.get(f"{parsed.scheme}_proxy")
        or os.environ.get(f"{parsed.scheme.upper()}_PROXY")
    )
    if not allow_private and not proxied and is_private_host(parsed.hostname):
        raise AuditError(
            f"refusing private/non-global host {parsed.hostname}; "
            "use --allow-private only for an owner-controlled local test"
        )
    return parsed


class RedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allow_private: bool) -> None:
        super().__init__()
        self.allow_private = allow_private
        self.chain: list[dict[str, Any]] = []

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        validate_url(newurl, self.allow_private)
        self.chain.append({"status": code, "from": req.full_url, "to": newurl})
        if len(self.chain) > 5:
            raise AuditError("more than 5 redirects")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_via_curl(url: str, timeout: float, allow_private: bool) -> dict[str, Any]:
    """Fallback for environments where urllib truncates chunked responses
    (observed behind some egress proxies). Uses curl if present."""
    curl = shutil.which("curl")
    if not curl:
        raise AuditError(f"fetch failed for {url}: incomplete response and no curl fallback")
    with tempfile.TemporaryDirectory() as tmp:
        header_path = Path(tmp) / "headers.txt"
        body_path = Path(tmp) / "body.bin"
        result = subprocess.run(
            [curl, "-sS", "-L", "--max-redirs", "5",
             "--max-time", str(max(1, int(timeout))),
             "-A", USER_AGENT, "-D", str(header_path), "-o", str(body_path),
             "-w", "%{http_code}\t%{url_effective}", url],
            capture_output=True, text=True, timeout=timeout + 10, check=False,
        )
        if result.returncode != 0:
            raise AuditError(f"fetch failed for {url}: curl exit {result.returncode}: {result.stderr.strip()[:200]}")
        status_text, _, final_url = result.stdout.partition("\t")
        validate_url(final_url or url, allow_private)
        body = body_path.read_bytes()
        if len(body) > MAX_BYTES:
            raise AuditError(f"response exceeds {MAX_BYTES} bytes: {url}")
        headers: dict[str, str] = {}
        redirects: list[dict[str, Any]] = []
        blocks = header_path.read_text(errors="replace").split("\r\n\r\n")
        for block in blocks:
            lines = [line for line in block.splitlines() if line.strip()]
            if not lines or not lines[0].startswith("HTTP/"):
                continue
            block_headers = {}
            for line in lines[1:]:
                if ":" in line:
                    key, value = line.split(":", 1)
                    block_headers[key.strip().lower()] = value.strip()
            code = int(lines[0].split()[1])
            if code in (301, 302, 303, 307, 308) and "location" in block_headers:
                validate_url(urllib.parse.urljoin(url, block_headers["location"]), allow_private)
                redirects.append({"status": code, "from": url, "to": block_headers["location"]})
            headers = block_headers
        charset = "utf-8"
        content_type = headers.get("content-type", "")
        if "charset=" in content_type:
            charset = content_type.split("charset=", 1)[1].split(";")[0].strip() or "utf-8"
        return {
            "requested_url": url,
            "final_url": final_url or url,
            "status": int(status_text or 0),
            "headers": headers,
            "redirects": redirects,
            "text": body.decode(charset, errors="replace"),
            "bytes": len(body),
        }


def fetch(url: str, timeout: float, allow_private: bool) -> dict[str, Any]:
    validate_url(url, allow_private)
    handler = RedirectHandler(allow_private)
    opener = urllib.request.build_opener(handler)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise AuditError(f"response exceeds {MAX_BYTES} bytes: {url}")
            charset = response.headers.get_content_charset() or "utf-8"
            return {
                "requested_url": url,
                "final_url": response.geturl(),
                "status": response.status,
                "headers": {key.lower(): value for key, value in response.headers.items()},
                "redirects": handler.chain,
                "text": body.decode(charset, errors="replace"),
                "bytes": len(body),
            }
    except urllib.error.HTTPError as exc:
        body = exc.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise AuditError(f"response exceeds {MAX_BYTES} bytes: {url}") from exc
        charset = exc.headers.get_content_charset() or "utf-8" if exc.headers else "utf-8"
        return {
            "requested_url": url,
            "final_url": exc.geturl(),
            "status": exc.code,
            "headers": {key.lower(): value for key, value in exc.headers.items()} if exc.headers else {},
            "redirects": handler.chain,
            "text": body.decode(charset, errors="replace"),
            "bytes": len(body),
        }
    except http.client.HTTPException:
        # Truncated chunked bodies etc.: retry through curl, which handles
        # proxied transfers more robustly; never leak a traceback.
        return fetch_via_curl(url, timeout, allow_private)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise AuditError(f"fetch failed for {url}: {exc}") from exc


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.in_title = False
        self.meta: list[dict[str, str]] = []
        self.links: list[dict[str, str]] = []
        self.anchors: list[str] = []
        self.headings: list[dict[str, str]] = []
        self.current_heading: str | None = None
        self.heading_parts: list[str] = []
        self.json_ld: list[str] = []
        self.in_json_ld = False
        self.script_parts: list[str] = []
        self.text_parts: list[str] = []
        self.hidden_text_parts: list[str] = []
        self.hidden_depth = 0
        self.list_count = 0
        self.table_count = 0
        self.time_values: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        style = values.get("style", "").replace(" ", "").lower()
        if "hidden" in values or "display:none" in style or "visibility:hidden" in style:
            self.hidden_depth += 1
        if tag == "title":
            self.in_title = True
        elif tag == "meta":
            self.meta.append(values)
        elif tag == "link":
            self.links.append(values)
        elif tag == "a" and values.get("href"):
            self.anchors.append(values["href"])
        elif tag in {"h1", "h2", "h3"}:
            self.current_heading = tag
            self.heading_parts = []
        elif tag == "script" and values.get("type", "").lower() == "application/ld+json":
            self.in_json_ld = True
            self.script_parts = []
        elif tag in {"ul", "ol"}:
            self.list_count += 1
        elif tag == "table":
            self.table_count += 1
        elif tag == "time" and values.get("datetime"):
            self.time_values.append(values["datetime"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        elif tag in {"h1", "h2", "h3"} and self.current_heading == tag:
            text = normalize_space(" ".join(self.heading_parts))
            self.headings.append({"level": tag, "text": text})
            self.current_heading = None
            self.heading_parts = []
        elif tag == "script" and self.in_json_ld:
            self.json_ld.append("".join(self.script_parts).strip())
            self.in_json_ld = False
            self.script_parts = []
        # Hidden depth is intentionally conservative; malformed HTML may leave
        # it positive, which is itself useful audit evidence.
        if self.hidden_depth and tag in {"div", "section", "span", "p", "li"}:
            self.hidden_depth = max(0, self.hidden_depth - 1)

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.current_heading:
            self.heading_parts.append(data)
        if self.in_json_ld:
            self.script_parts.append(data)
        elif data.strip():
            if self.hidden_depth:
                self.hidden_text_parts.append(data)
            else:
                self.text_parts.append(data)


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_match(text: str) -> str:
    return re.sub(r"[^0-9a-z\u3400-\u9fff]+", " ", text.lower()).strip()


def meta_value(parser: PageParser, key: str) -> str | None:
    for item in parser.meta:
        if item.get("name", "").lower() == key or item.get("property", "").lower() == key:
            return item.get("content") or None
    return None


def walk_json(value: Any):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_json(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_json(child)


def finding(
    severity: str, code: str, url: str, evidence: str, recommendation: str
) -> dict[str, str]:
    return {
        "id": f"{url}|{code}",
        "severity": severity,
        "code": code,
        "url": url,
        "evidence": evidence,
        "recommendation": recommendation,
        "owner": None,
        "retest_result": None,
    }


def audit_document(document: dict[str, Any]) -> dict[str, Any]:
    url = document["final_url"]
    parser = PageParser()
    parser.feed(document["text"])
    title = normalize_space(" ".join(parser.title_parts))
    description = meta_value(parser, "description")
    robots_meta = meta_value(parser, "robots")
    x_robots = document.get("headers", {}).get("x-robots-tag")
    canonicals = [
        urllib.parse.urljoin(url, item["href"])
        for item in parser.links
        if "canonical" in item.get("rel", "").lower().split() and item.get("href")
    ]
    hreflang = [
        {
            "hreflang": item.get("hreflang", ""),
            "href": urllib.parse.urljoin(url, item["href"]),
        }
        for item in parser.links
        if item.get("hreflang") and item.get("href")
    ]
    h1 = [item["text"] for item in parser.headings if item["level"] == "h1"]
    question_headings = [
        item["text"]
        for item in parser.headings
        if item["level"] in {"h2", "h3"}
        and (item["text"].endswith("?") or item["text"].endswith("？"))
    ]
    visible_text = normalize_space(" ".join(parser.text_parts))
    hidden_text = normalize_space(" ".join(parser.hidden_text_parts))
    absolute_links = [urllib.parse.urljoin(url, href) for href in parser.anchors]
    page_host = urllib.parse.urlparse(url).hostname
    internal_links = sorted(
        {
            link.split("#", 1)[0]
            for link in absolute_links
            if urllib.parse.urlparse(link).hostname == page_host
            and urllib.parse.urlparse(link).scheme in {"http", "https"}
        }
    )
    external_links = sorted(
        {
            link.split("#", 1)[0]
            for link in absolute_links
            if urllib.parse.urlparse(link).hostname not in {None, page_host}
            and urllib.parse.urlparse(link).scheme in {"http", "https"}
        }
    )

    json_ld_types: list[str] = []
    faq_questions: list[str] = []
    findings: list[dict[str, str]] = []

    if document["status"] >= 400:
        findings.append(
            finding("P0", "http-error", url, f"HTTP {document['status']}", "Fix the URL or remove it from the sitemap.")
        )
    if not title:
        findings.append(finding("P1", "missing-title", url, "No non-empty <title>.", "Add a unique title matching the page job."))
    if not description:
        findings.append(
            finding("P2", "missing-meta-description", url, "No meta description.", "Add a factual summary; do not keyword-stuff it.")
        )
    if len(h1) != 1:
        findings.append(
            finding(
                "P1" if not h1 else "P2",
                "h1-count",
                url,
                f"Found {len(h1)} H1 headings.",
                "Use one H1 that matches the page job.",
            )
        )
    if len(canonicals) != 1:
        findings.append(
            finding(
                "P1",
                "canonical-count",
                url,
                f"Found {len(canonicals)} canonical links.",
                "Declare exactly one canonical URL.",
            )
        )
    elif canonicals[0].split("#", 1)[0].rstrip("/") != url.split("#", 1)[0].rstrip("/"):
        findings.append(
            finding(
                "P2",
                "canonical-differs-from-final-url",
                url,
                f"Canonical is {canonicals[0]}.",
                "Confirm this is intentional; sitemap URLs should normally be self-canonical.",
            )
        )
    robots_text = " ".join(filter(None, [robots_meta, x_robots])).lower()
    if "noindex" in robots_text or re.search(r"\bnone\b", robots_text):
        findings.append(
            finding(
                "P0",
                "noindex",
                url,
                f"Robots directive: {robots_text}",
                "Remove noindex from intended public pages or remove the URL from the sitemap.",
            )
        )
    if len(visible_text) < 200:
        findings.append(
            finding(
                "P1",
                "thin-or-js-shell",
                url,
                f"Only {len(visible_text)} visible text characters in initial HTML.",
                "Confirm the main answer is present without client-side rendering.",
            )
        )
    if hidden_text and len(hidden_text) > max(200, len(visible_text) * 0.25):
        findings.append(
            finding(
                "P2",
                "substantial-hidden-text",
                url,
                f"{len(hidden_text)} hidden text characters detected.",
                "Review for cloaking, injected text, or inaccessible content; legitimate collapsed UI may explain it.",
            )
        )

    for index, raw in enumerate(parser.json_ld):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            findings.append(
                finding(
                    "P1",
                    "invalid-json-ld",
                    url,
                    f"JSON-LD block {index + 1}: {exc.msg} at line {exc.lineno} column {exc.colno}.",
                    "Fix the JSON syntax and revalidate.",
                )
            )
            continue
        for node in walk_json(parsed):
            node_type = node.get("@type")
            if isinstance(node_type, str):
                json_ld_types.append(node_type)
            elif isinstance(node_type, list):
                json_ld_types.extend(str(item) for item in node_type)
            if "aggregateRating" in node or node_type == "AggregateRating":
                findings.append(
                    finding(
                        "P1",
                        "rating-schema-review",
                        url,
                        "AggregateRating markup is present.",
                        "Keep it only if ratings are real, visible, eligible, and independently defensible.",
                    )
                )
            if node_type == "Question" and isinstance(node.get("name"), str):
                faq_questions.append(node["name"])

    visible_normalized = normalize_for_match(visible_text)
    for question in faq_questions:
        if normalize_for_match(question) not in visible_normalized:
            findings.append(
                finding(
                    "P1",
                    "faq-schema-not-visible",
                    url,
                    f"FAQ question is not visible in initial HTML: {question}",
                    "Make schema match visible Q&A exactly or remove the markup.",
                )
            )

    signals = {
        "question_headings": question_headings,
        "lists": parser.list_count,
        "tables": parser.table_count,
        "external_source_links": len(external_links),
        "date_signals": sorted(
            set(
                parser.time_values
                + [
                    value
                    for value in [
                        meta_value(parser, "article:modified_time"),
                        meta_value(parser, "article:published_time"),
                        meta_value(parser, "date"),
                    ]
                    if value
                ]
            )
        ),
        "author_signal": bool(meta_value(parser, "author")),
        "visible_text_characters": len(visible_text),
        "note": "Signals are observable evidence only; they do not predict ranking or citation.",
    }

    page = {
        "requested_url": document["requested_url"],
        "final_url": url,
        "status": document["status"],
        "bytes": document["bytes"],
        "redirects": document.get("redirects", []),
        "title": title or None,
        "meta_description": description,
        "robots_meta": robots_meta,
        "x_robots_tag": x_robots,
        "canonical": canonicals[0] if len(canonicals) == 1 else canonicals,
        "hreflang": hreflang,
        "h1": h1,
        "headings": parser.headings,
        "json_ld_types": sorted(set(json_ld_types)),
        "internal_links": internal_links,
        "external_links": external_links,
        "answer_readiness_signals": signals,
        "content_sha256": hashlib.sha256(document["text"].encode("utf-8")).hexdigest(),
        "findings": findings,
    }
    return page


def parse_sitemap(text: str) -> list[str]:
    root = ET.fromstring(text)
    urls = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] == "loc" and element.text:
            urls.append(element.text.strip())
    return urls


def load_sitemap(source: str, timeout: float, allow_private: bool) -> list[str]:
    if re.match(r"https?://", source):
        document = fetch(source, timeout, allow_private)
        if document["status"] >= 400:
            raise AuditError(f"sitemap returned HTTP {document['status']}: {source}")
        text = document["text"]
    else:
        path = Path(source)
        raw = path.read_bytes()
        if path.suffix == ".gz":
            raw = gzip.decompress(raw)
        text = raw.decode("utf-8", errors="replace")
    try:
        return parse_sitemap(text)
    except ET.ParseError as exc:
        raise AuditError(f"invalid sitemap XML: {exc}") from exc


def cross_page_findings(pages: list[dict[str, Any]]) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    for field, code in [("title", "duplicate-title"), ("canonical", "duplicate-canonical")]:
        values: dict[str, list[str]] = defaultdict(list)
        for page in pages:
            value = page.get(field)
            if isinstance(value, str) and value:
                values[value].append(page["final_url"])
        for value, urls in values.items():
            if len(urls) > 1:
                findings.append(
                    finding(
                        "P2",
                        code,
                        urls[0],
                        f"{field} {value!r} is shared by {len(urls)} audited pages: {', '.join(urls)}",
                        "Confirm each indexable URL has a distinct job and canonical.",
                    )
                )

    audited = {page["final_url"].split("#", 1)[0] for page in pages}
    inbound: Counter[str] = Counter()
    for page in pages:
        for link in page["internal_links"]:
            if link in audited and link != page["final_url"].split("#", 1)[0]:
                inbound[link] += 1
    if len(pages) > 1:
        for page in pages:
            url = page["final_url"].split("#", 1)[0]
            page["inbound_links_from_audited_set"] = inbound[url]
            # The first page is often the homepage/entry point; do not call it
            # an orphan merely because the sample contains no page linking home.
            if inbound[url] == 0 and page is not pages[0]:
                findings.append(
                    finding(
                        "P2",
                        "no-inbound-link-in-audited-set",
                        url,
                        "No other audited page links to this URL.",
                        "Check the full internal-link graph; add a relevant contextual link if this is a real orphan.",
                    )
                )
    return findings


def snapshot(pages: list[dict[str, Any]], findings: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "pages": [
            {
                key: page.get(key)
                for key in [
                    "final_url",
                    "status",
                    "title",
                    "meta_description",
                    "robots_meta",
                    "x_robots_tag",
                    "canonical",
                    "hreflang",
                    "h1",
                    "json_ld_types",
                    "content_sha256",
                ]
            }
            for page in pages
        ],
        "finding_codes": sorted(
            f"{item['url']}|{item['severity']}|{item['code']}" for item in findings
        ),
    }


def diff_snapshot(current: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    current_pages = {page["final_url"]: page for page in current["pages"]}
    previous_pages = {page["final_url"]: page for page in previous.get("pages", [])}
    changed = []
    for url in sorted(set(current_pages) & set(previous_pages)):
        fields = []
        for field in current_pages[url]:
            if field != "final_url" and current_pages[url].get(field) != previous_pages[url].get(field):
                fields.append(field)
        if fields:
            changed.append({"url": url, "changed_fields": fields})
    current_codes = set(current["finding_codes"])
    previous_codes = set(previous.get("finding_codes", []))
    return {
        "added_pages": sorted(set(current_pages) - set(previous_pages)),
        "removed_pages": sorted(set(previous_pages) - set(current_pages)),
        "changed_pages": changed,
        "new_findings": sorted(current_codes - previous_codes),
        "resolved_findings": sorted(previous_codes - current_codes),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", nargs="*", help="Public page URLs to audit")
    parser.add_argument("--file", action="append", default=[], help="Local HTML file; repeatable")
    parser.add_argument("--base-url", help="Base URL for a single --file audit")
    parser.add_argument("--sitemap", help="Sitemap URL or local XML/.xml.gz file")
    parser.add_argument("--max-pages", type=int, default=50)
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("--allow-private", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="Exit 3 when P0/P1 findings exist")
    parser.add_argument("--snapshot-out")
    parser.add_argument("--diff", help="Previous snapshot JSON to compare")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.max_pages < 1 or args.timeout <= 0:
        print("error: --max-pages and --timeout must be positive", file=sys.stderr)
        return 2
    if args.base_url and len(args.file) != 1:
        print("error: --base-url requires exactly one --file", file=sys.stderr)
        return 2

    urls = list(args.urls)
    try:
        if args.sitemap:
            sitemap_urls = load_sitemap(args.sitemap, args.timeout, args.allow_private)
            # A sitemap index contains child sitemaps. Expand one level only;
            # deeper nesting is reported by the resulting URL list and should
            # be audited explicitly rather than crawled without bound.
            expanded: list[str] = []
            for item in sitemap_urls:
                if item.lower().endswith((".xml", ".xml.gz")) and len(expanded) < args.max_pages:
                    expanded.extend(load_sitemap(item, args.timeout, args.allow_private))
                else:
                    expanded.append(item)
            urls.extend(expanded[: args.max_pages])

        documents = [fetch(url, args.timeout, args.allow_private) for url in urls]
        for filename in args.file:
            path = Path(filename)
            text = path.read_text(encoding="utf-8", errors="replace")
            base = args.base_url or f"https://example.invalid/{path.name}"
            documents.append(
                {
                    "requested_url": str(path),
                    "final_url": base,
                    "status": 200,
                    "headers": {},
                    "redirects": [],
                    "text": text,
                    "bytes": len(text.encode("utf-8")),
                }
            )
    except (AuditError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not documents:
        print("error: provide at least one URL, --file, or --sitemap", file=sys.stderr)
        return 2

    pages = [audit_document(document) for document in documents]
    findings = [item for page in pages for item in page["findings"]]
    findings.extend(cross_page_findings(pages))
    severity_counts = Counter(item["severity"] for item in findings)
    current_snapshot = snapshot(pages, findings)
    result: dict[str, Any] = {
        "schema_version": 1,
        "tool": "audit-pages.py",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "inputs": {"urls": urls, "files": args.file, "sitemap": args.sitemap},
        "limitations": [
            "Initial HTML only; client-rendered content and verified crawler identity are not proven.",
            "Answer-readiness signals do not predict ranking or AI citation.",
        ],
        "pages": pages,
        "findings": findings,
        "summary": {
            "pages": len(pages),
            "findings_by_severity": dict(sorted(severity_counts.items())),
            "score": None,
            "score_note": "No aggregate score is calculated; use evidenced findings and measured outcomes.",
        },
    }
    if args.diff:
        try:
            previous = json.loads(Path(args.diff).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: cannot read snapshot {args.diff}: {exc}", file=sys.stderr)
            return 2
        result["diff"] = diff_snapshot(current_snapshot, previous)
    if args.snapshot_out:
        try:
            Path(args.snapshot_out).write_text(
                json.dumps(current_snapshot, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            print(f"error: cannot write snapshot: {exc}", file=sys.stderr)
            return 2

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        for page in pages:
            print(f"{page['status']} {page['final_url']} — {page['title'] or '(no title)'}")
        print(
            f"\nPages: {len(pages)}. Findings: "
            + (", ".join(f"{key}={value}" for key, value in sorted(severity_counts.items())) or "none")
        )
        for item in findings:
            print(f"[{item['severity']}] {item['code']} {item['url']}: {item['evidence']}")
        if "diff" in result:
            print("\nDiff:")
            print(json.dumps(result["diff"], ensure_ascii=False, indent=2, sort_keys=True))
        print("\nNo aggregate score is calculated.")

    if args.strict and any(item["severity"] in {"P0", "P1"} for item in findings):
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
