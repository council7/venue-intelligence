"""
integrations/toast_sync.py
--------------------------
Nightly Toast → venue database sync.

Usage:
    python -m integrations.toast_sync                  # yesterday
    python -m integrations.toast_sync --date 2026-05-08
    python -m integrations.toast_sync --dry-run      # fetch + print, no DB write

Scheduled via .github/workflows/toast_sync.yml (runs before the daily report).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db import upsert_event_sales
from integrations.toast_client import ToastAPIError, ToastClient, ToastConfigError


def _parse_date(value: str | None) -> date:
    if not value:
        return date.today() - timedelta(days=1)
    return date.fromisoformat(value)


def run_sync(target_date: date, *, dry_run: bool = False) -> dict:
    client = ToastClient()
    sales = client.fetch_daily_sales(target_date)

    result = {
        "date": sales.business_date,
        "bar_sales": sales.bar_sales,
        "food_sales": sales.food_sales,
        "transactions": sales.transactions,
        "order_count": sales.order_count,
        "category_totals": sales.category_totals,
        "dry_run": dry_run,
    }

    if dry_run:
        result["event_id"] = None
        return result

    event_id = upsert_event_sales(
        sales.business_date,
        bar_sales=sales.bar_sales,
        food_sales=sales.food_sales,
        transactions=sales.transactions,
    )
    result["event_id"] = event_id
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync Toast POS sales into venue database")
    parser.add_argument(
        "--date",
        help="Business date to sync (YYYY-MM-DD). Defaults to yesterday.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch from Toast and print results without writing to the database.",
    )
    args = parser.parse_args(argv)

    try:
        target_date = _parse_date(args.date)
        result = run_sync(target_date, dry_run=args.dry_run)
        print(json.dumps(result, indent=2))
        return 0
    except ToastConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except ToastAPIError as exc:
        print(f"Toast API error: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001 — CLI entrypoint
        print(f"Sync failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
