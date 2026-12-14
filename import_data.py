"""Standalone CSV & JSONL batch importer CLI for HarborFlow.

Reads immutable customer CSV (`harborflow_orders.csv`) and JSONL (`carrier_events.jsonl`,
`invalid_events.jsonl`) fixtures without modifying them in place, and sends normalized
JSON batches either to the running HTTP Batch API (`--base-url`, default) or directly to
`harborflow.engine` (`--mode engine`).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
DEFAULT_ORDERS_CSV = REPO_ROOT / "data" / "harborflow_orders.csv"
DEFAULT_EVENTS_JSONL = REPO_ROOT / "data" / "carrier_events.jsonl"


def load_orders_from_csv(csv_path: Path | str) -> list[dict[str, Any]]:
    """Load orders from UTF-8 CSV without silently mutating/trimming cell values."""
    path = Path(csv_path)
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [dict(row) for row in reader]


def load_events_from_jsonl(jsonl_path: Path | str) -> list[dict[str, Any]]:
    """Load event JSON objects line-by-line from a UTF-8 JSONL file."""
    path = Path(jsonl_path)
    events: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        stripped = raw_line.strip()
        if not stripped:
            continue
        parsed = json.loads(stripped)
        if not isinstance(parsed, dict):
            raise ValueError(f"Line {line_no} in {path.name} is not a JSON object.")
        events.append(parsed)
    return events


def post_json(base_url: str, endpoint: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """POST a JSON payload to the HarborFlow HTTP API using stdlib urllib."""
    url = base_url.rstrip("/") + endpoint
    raw_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=raw_bytes,
        method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body_text)
        except Exception:
            parsed = {"error": body_text}
        return exc.code, parsed


def run_import(
    *,
    orders_csv: Path | None = None,
    events_jsonl: Path | None = None,
    mode: str = "http",
    base_url: str = "http://127.0.0.1:8000",
) -> dict[str, Any]:
    """Import orders CSV and/or events JSONL via HTTP API or direct engine call."""
    summary: dict[str, Any] = {"mode": mode}

    if mode == "engine":
        from harborflow.engine import get_default_engine

        engine = get_default_engine()
        if orders_csv is not None:
            orders = load_orders_from_csv(orders_csv)
            summary["orders_import"] = engine.import_orders(orders)
        if events_jsonl is not None:
            events = load_events_from_jsonl(events_jsonl)
            summary["events_import"] = engine.import_events(events)
        return summary

    if orders_csv is not None:
        orders = load_orders_from_csv(orders_csv)
        status, body = post_json(base_url, "/api/v1/import/orders", {"orders": orders})
        summary["orders_import"] = {"http_status": status, "response": body}
    if events_jsonl is not None:
        events = load_events_from_jsonl(events_jsonl)
        status, body = post_json(base_url, "/api/v1/import/events", {"events": events})
        summary["events_import"] = {"http_status": status, "response": body}
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Import HarborFlow CSV orders and JSONL carrier events into the batch API or engine."
    )
    parser.add_argument(
        "--orders-csv",
        type=Path,
        default=DEFAULT_ORDERS_CSV,
        help="Path to orders CSV file (default: data/harborflow_orders.csv).",
    )
    parser.add_argument(
        "--events-jsonl",
        type=Path,
        default=DEFAULT_EVENTS_JSONL,
        help="Path to events JSONL file (default: data/carrier_events.jsonl).",
    )
    parser.add_argument(
        "--skip-orders",
        action="store_true",
        help="Skip importing orders CSV.",
    )
    parser.add_argument(
        "--skip-events",
        action="store_true",
        help="Skip importing events JSONL.",
    )
    parser.add_argument(
        "--mode",
        choices=("http", "engine"),
        default="http",
        help="Target mode: 'http' posts to running FastAPI API; 'engine' calls harborflow.engine directly.",
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="Base URL of running HarborFlow API (default: http://127.0.0.1:8000).",
    )
    args = parser.parse_args(argv)

    result = run_import(
        orders_csv=None if args.skip_orders else args.orders_csv,
        events_jsonl=None if args.skip_events else args.events_jsonl,
        mode=args.mode,
        base_url=args.base_url,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
