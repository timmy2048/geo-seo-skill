#!/usr/bin/env python3
"""Deterministic analysis of Google Search Console CSV exports.

The input is an owner-exported CSV. This tool does not call Google, store
credentials, estimate search volume, or synthesize an SEO/GEO score. It only
recalculates transparent diagnostics from the rows supplied.

Supported columns (English or common Chinese export labels):
  Query, Page, Clicks, Impressions, CTR, Position

Examples:
  ./scripts/analyze-gsc.py current.csv
  ./scripts/analyze-gsc.py current.csv --previous previous.csv --json
  ./scripts/analyze-gsc.py queries.csv \
      --current-total-clicks 1200 --current-total-impressions 50000
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALIASES = {
    "query": {"query", "queries", "top queries", "查询", "搜索查询", "查询字词", "热门查询", "查询数"},
    "page": {"page", "pages", "top pages", "url", "网页", "页面", "着陆页", "排名靠前的网页", "热门网页"},
    "clicks": {"clicks", "click", "点击次数", "点击量", "点击"},
    "impressions": {"impressions", "impression", "展示", "展示次数", "展示量", "曝光次数", "曝光"},
    "ctr": {"ctr", "点击率"},
    "position": {"position", "average position", "排名", "平均排名", "位置"},
}


def parse_number(value: str | None, *, percent: bool = False) -> float:
    if value is None:
        return 0.0
    text = value.strip().replace(",", "").replace("，", "")
    if not text or text in {"-", "—"}:
        return 0.0
    is_percent = text.endswith("%")
    if is_percent:
        text = text[:-1]
    number = float(text)
    if percent and (is_percent or number > 1):
        return number / 100.0
    return number


def canonical_header(header: str) -> str | None:
    normalized = header.strip().lower().replace("_", " ")
    for field, aliases in ALIASES.items():
        if normalized in aliases:
            return field
    return None


def read_rows(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"{path}: CSV has no header row")
        mapping = {name: canonical_header(name) for name in reader.fieldnames}
        fields = {field for field in mapping.values() if field}
        if "impressions" not in fields:
            raise ValueError(f"{path}: missing an Impressions column")
        if not ({"query", "page"} & fields):
            raise ValueError(f"{path}: needs a Query and/or Page column")

        rows: list[dict[str, Any]] = []
        for raw in reader:
            row: dict[str, Any] = {"query": "", "page": ""}
            for original, field in mapping.items():
                if not field:
                    continue
                value = raw.get(original, "")
                if field in {"query", "page"}:
                    row[field] = (value or "").strip()
                elif field == "ctr":
                    row[field] = parse_number(value, percent=True)
                else:
                    row[field] = parse_number(value)
            row.setdefault("clicks", 0.0)
            row.setdefault("position", 0.0)
            if "ctr" not in row:
                row["ctr"] = row["clicks"] / row["impressions"] if row["impressions"] else 0.0
            # GSC exports sometimes include a totals row. It has no query/page
            # and would double-count detail diagnostics, so exclude it here.
            if row["query"] or row["page"]:
                rows.append(row)
    return rows


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    clicks = sum(row["clicks"] for row in rows)
    impressions = sum(row["impressions"] for row in rows)
    weighted_position = (
        sum(row["position"] * row["impressions"] for row in rows if row["position"] > 0)
        / sum(row["impressions"] for row in rows if row["position"] > 0)
        if any(row["position"] > 0 and row["impressions"] > 0 for row in rows)
        else None
    )
    return {
        "rows": len(rows),
        "clicks": clicks,
        "impressions": impressions,
        "ctr": clicks / impressions if impressions else 0.0,
        "impression_weighted_position": weighted_position,
    }


def public_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "query": row["query"] or None,
        "page": row["page"] or None,
        "clicks": row["clicks"],
        "impressions": row["impressions"],
        "ctr": row["ctr"],
        "position": row["position"] or None,
    }


def quick_wins(rows: list[dict[str, Any]], min_impressions: float, limit: int) -> list[dict[str, Any]]:
    selected = [
        row
        for row in rows
        if 8 <= row["position"] <= 20 and row["impressions"] >= min_impressions
    ]
    selected.sort(key=lambda row: (-row["impressions"], row["position"]))
    return [public_row(row) for row in selected[:limit]]


def position_bucket(position: float) -> str | None:
    if 1 <= position <= 3:
        return "1-3"
    if position <= 7:
        return "4-7"
    if position <= 10:
        return "8-10"
    if position <= 20:
        return "11-20"
    if position > 20:
        return "21+"
    return None


def ctr_outliers(rows: list[dict[str, Any]], min_impressions: float, limit: int) -> list[dict[str, Any]]:
    buckets: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        bucket = position_bucket(row["position"])
        if bucket and row["impressions"] >= min_impressions:
            buckets[bucket].append(row["ctr"])
    medians = {
        bucket: statistics.median(values)
        for bucket, values in buckets.items()
        if len(values) >= 5
    }
    findings = []
    for row in rows:
        bucket = position_bucket(row["position"])
        if not bucket or bucket not in medians or row["impressions"] < min_impressions:
            continue
        median = medians[bucket]
        if median > 0 and row["ctr"] < median * 0.5:
            item = public_row(row)
            item.update(
                {
                    "position_bucket": bucket,
                    "bucket_median_ctr": median,
                    "ctr_ratio_to_bucket_median": row["ctr"] / median,
                    "note": "Diagnostic only; compare intent and SERP features before rewriting.",
                }
            )
            findings.append(item)
    findings.sort(key=lambda item: (-item["impressions"], item["ctr_ratio_to_bucket_median"]))
    return findings[:limit]


def cannibalization(rows: list[dict[str, Any]], min_impressions: float, limit: int) -> list[dict[str, Any]]:
    by_query: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["query"] and row["page"]:
            by_query[row["query"]].append(row)

    findings = []
    for query, pages in by_query.items():
        # Aggregate duplicate query/page rows first.
        aggregated: dict[str, dict[str, Any]] = {}
        for row in pages:
            item = aggregated.setdefault(
                row["page"], {"page": row["page"], "clicks": 0.0, "impressions": 0.0}
            )
            item["clicks"] += row["clicks"]
            item["impressions"] += row["impressions"]
        page_rows = list(aggregated.values())
        total_impressions = sum(item["impressions"] for item in page_rows)
        total_clicks = sum(item["clicks"] for item in page_rows)
        if len(page_rows) < 2 or total_impressions < min_impressions:
            continue
        basis = "clicks" if total_clicks > 0 else "impressions"
        denominator = total_clicks if basis == "clicks" else total_impressions
        shares = sorted((item[basis] / denominator for item in page_rows), reverse=True)
        hhi = sum(share * share for share in shares)
        second_share = shares[1] if len(shares) > 1 else 0.0
        if second_share >= 0.20 or hhi < 0.65:
            findings.append(
                {
                    "query": query,
                    "pages": sorted(page_rows, key=lambda item: -item["impressions"]),
                    "total_clicks": total_clicks,
                    "total_impressions": total_impressions,
                    "share_basis": basis,
                    "hhi": hhi,
                    "second_page_share": second_share,
                    "note": "Possible split intent; inspect both pages before merging or redirecting.",
                }
            )
    findings.sort(key=lambda item: -item["total_impressions"])
    return findings[:limit]


def aggregate_by(rows: list[dict[str, Any]], field: str) -> dict[str, dict[str, float]]:
    result: dict[str, dict[str, float]] = {}
    for row in rows:
        key = row[field]
        if not key:
            continue
        item = result.setdefault(key, {"clicks": 0.0, "impressions": 0.0})
        item["clicks"] += row["clicks"]
        item["impressions"] += row["impressions"]
    return result


def declines(
    current: list[dict[str, Any]],
    previous: list[dict[str, Any]],
    field: str,
    min_previous_impressions: float,
    limit: int,
) -> list[dict[str, Any]]:
    current_map = aggregate_by(current, field)
    previous_map = aggregate_by(previous, field)
    findings = []
    for key, before in previous_map.items():
        if before["impressions"] < min_previous_impressions:
            continue
        after = current_map.get(key, {"clicks": 0.0, "impressions": 0.0})
        impression_ratio = after["impressions"] / before["impressions"]
        if impression_ratio < 0.20:
            findings.append(
                {
                    field: key,
                    "previous_clicks": before["clicks"],
                    "current_clicks": after["clicks"],
                    "previous_impressions": before["impressions"],
                    "current_impressions": after["impressions"],
                    "impression_ratio": impression_ratio,
                    "click_change": after["clicks"] - before["clicks"],
                }
            )
    findings.sort(key=lambda item: item["click_change"])
    return findings[:limit]


def hidden_queries(
    rows: list[dict[str, Any]],
    total_clicks: float | None,
    total_impressions: float | None,
) -> dict[str, Any] | None:
    if total_clicks is None and total_impressions is None:
        return None
    detail_clicks = sum(row["clicks"] for row in rows)
    detail_impressions = sum(row["impressions"] for row in rows)
    result: dict[str, Any] = {
        "detail_clicks": detail_clicks,
        "detail_impressions": detail_impressions,
        "method": "property total minus exported query-detail rows",
    }
    valid = True
    if total_clicks is not None:
        result["total_clicks"] = total_clicks
        result["hidden_clicks"] = total_clicks - detail_clicks
        valid = valid and result["hidden_clicks"] >= 0
    if total_impressions is not None:
        result["total_impressions"] = total_impressions
        result["hidden_impressions"] = total_impressions - detail_impressions
        valid = valid and result["hidden_impressions"] >= 0
    result["available"] = valid
    if not valid:
        result["note"] = (
            "Unavailable: detail rows exceed a supplied total, which usually means "
            "different filters/date ranges or a truncated export. Do not report a hidden value."
        )
    else:
        result["note"] = (
            "This estimates anonymized-query volume only when totals and detail rows use "
            "the same property, dates, filters, and complete export."
        )
    return result


def analyze(args: argparse.Namespace) -> dict[str, Any]:
    current = read_rows(Path(args.current))
    result: dict[str, Any] = {
        "schema_version": 1,
        "tool": "analyze-gsc.py",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "current_file": args.current,
            "previous_file": args.previous,
            "min_impressions": args.min_impressions,
        },
        "summary": summary(current),
        "quick_wins_position_8_20": quick_wins(current, args.min_impressions, args.limit),
        "ctr_outliers_vs_position_bucket": ctr_outliers(
            current, args.min_impressions, args.limit
        ),
        "possible_query_cannibalization": cannibalization(
            current, args.min_impressions, args.limit
        ),
        "hidden_queries": hidden_queries(
            current, args.current_total_clicks, args.current_total_impressions
        ),
        "limitations": [
            "Rows are only as complete as the export; GSC anonymizes some queries and caps exports.",
            "Diagnostics do not predict clicks, rankings, indexation, or AI citations.",
            "Confirm property type, date range, filters, country, and device before comparing periods.",
        ],
    }
    if args.previous:
        previous = read_rows(Path(args.previous))
        result["previous_summary"] = summary(previous)
        result["lost_or_collapsed_queries"] = declines(
            current, previous, "query", args.min_impressions, args.limit
        )
        result["lost_or_collapsed_pages"] = declines(
            current, previous, "page", args.min_impressions, args.limit
        )
    return result


def print_text(result: dict[str, Any]) -> None:
    summary_data = result["summary"]
    print(
        "Summary: {rows} rows, {clicks:.0f} clicks, {impressions:.0f} impressions, "
        "CTR {ctr:.2%}".format(**summary_data)
    )
    sections = [
        ("Quick wins (position 8-20)", "quick_wins_position_8_20"),
        ("CTR outliers vs position bucket", "ctr_outliers_vs_position_bucket"),
        ("Possible query cannibalization", "possible_query_cannibalization"),
        ("Lost/collapsed queries", "lost_or_collapsed_queries"),
        ("Lost/collapsed pages", "lost_or_collapsed_pages"),
    ]
    for title, key in sections:
        if key not in result:
            continue
        print(f"\n{title}: {len(result[key])}")
        for item in result[key]:
            print("  " + json.dumps(item, ensure_ascii=False, sort_keys=True))
    if result.get("hidden_queries"):
        print("\nHidden queries:")
        print("  " + json.dumps(result["hidden_queries"], ensure_ascii=False, sort_keys=True))
    print("\nLimitations:")
    for limitation in result["limitations"]:
        print(f"  - {limitation}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current", help="Current-period GSC CSV export")
    parser.add_argument("--previous", help="Previous-period GSC CSV export")
    parser.add_argument("--min-impressions", type=float, default=100)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--current-total-clicks", type=float)
    parser.add_argument("--current-total-impressions", type=float)
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.min_impressions < 0 or args.limit < 1:
        print("error: --min-impressions must be >= 0 and --limit must be >= 1", file=sys.stderr)
        return 2
    try:
        result = analyze(args)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print_text(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
