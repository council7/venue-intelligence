"""
data/test_phase_seed.py
-----------------------
# ==============================================================
# ⚠  TESTING PHASE DATA — REMOVE BEFORE FINAL DEPLOYMENT  ⚠
#
#  This script inserts synthetic test events into the database.
#  All records are prefixed "[TEST]" in event_name so they are
#  trivially identifiable in the Event Intelligence dashboard.
#
#  TO REMOVE:
#    python data/test_phase_seed.py --purge
#  or delete all rows WHERE event_name LIKE '[TEST]%' manually.
#
#  DO NOT ship this data to production.
# ==============================================================

Covers two 30-day trend windows relative to today:
  prior window   → 60–31 days ago
  current window → last 30 days (after real sample CSV data ends)

Values are parameterised baselines with hard-coded realistic deviations
(±5–18%) to mimic organic night-to-night variance without true randomness,
so the dataset is deterministic and reproducible.

USAGE:
    python data/test_phase_seed.py              # seed (skips if already present)
    python data/test_phase_seed.py --reseed     # purge then seed fresh dates
    python data/test_phase_seed.py --purge      # remove all [TEST] rows
    python data/test_phase_seed.py --status     # show current count
"""

import argparse
import json
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from database.db import insert_event, load_events, save_optimizer_week, _use_postgres, _pg_conn, _init_pg

# Last date covered by sample_events.csv — test data starts the day after.
REAL_SAMPLE_END = date(2026, 5, 24)

# ---------------------------------------------------------------------------
# Event templates (metrics only — dates assigned at build time)
# Per-type baselines (approximate):
#   DJ Night Sat   : attendance 93, bar $3100, food $400, promo $275
#   Live Jazz Fri  : attendance 80, bar $2050, food $340, promo $145
#   Comedy Fri     : attendance 78, bar $2100, food $365, promo $120
#   Trivia Fri     : attendance 68, bar $1850, food $310, promo $78
#   Trivia weekday : attendance 50, bar $1330, food $230, promo $62
#   Wine Tasting   : attendance 58, bar $1330, food $1580, promo $95
#   Open Mic       : attendance 38, bar $590,  food $115, promo $40
#   Acoustic Sun   : attendance 44, bar $870,  food $270, promo $52
# ---------------------------------------------------------------------------

_PRIOR_TEMPLATES = [
    {
        "event_name": "[TEST] Friday Live Jazz",
        "event_type": "live_music",
        "capacity": 100, "ticket_price": 10.0,
        "bar_sales": 1980.0, "food_sales": 310.0,
        "promo_spend": 140.0, "attendance": 76, "peak_occupancy": 64,
    },
    {
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 2850.0, "food_sales": 375.0,
        "promo_spend": 255.0, "attendance": 88, "peak_occupancy": 85,
    },
    {
        "event_name": "[TEST] Sunday Acoustic Session",
        "event_type": "live_music",
        "capacity": 100, "ticket_price": 0.0,
        "bar_sales": 840.0, "food_sales": 255.0,
        "promo_spend": 50.0, "attendance": 42, "peak_occupancy": 38,
    },
    {
        "event_name": "[TEST] Comedy Night",
        "event_type": "comedy",
        "capacity": 100, "ticket_price": 12.0,
        "bar_sales": 1995.0, "food_sales": 345.0,
        "promo_spend": 115.0, "attendance": 74, "peak_occupancy": 68,
    },
    {
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3295.0, "food_sales": 415.0,
        "promo_spend": 300.0, "attendance": 96, "peak_occupancy": 93,
    },
    {
        "event_name": "[TEST] Wine & Spirits Tasting",
        "event_type": "tasting",
        "capacity": 100, "ticket_price": 25.0,
        "bar_sales": 1280.0, "food_sales": 1520.0,
        "promo_spend": 90.0, "attendance": 54, "peak_occupancy": 50,
    },
    {
        "event_name": "[TEST] Trivia Night",
        "event_type": "trivia",
        "capacity": 100, "ticket_price": 5.0,
        "bar_sales": 1740.0, "food_sales": 295.0,
        "promo_spend": 75.0, "attendance": 65, "peak_occupancy": 57,
    },
    {
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3050.0, "food_sales": 388.0,
        "promo_spend": 260.0, "attendance": 91, "peak_occupancy": 87,
    },
]

_CURRENT_TEMPLATES = [
    {
        "event_name": "[TEST] Trivia Night",
        "event_type": "trivia",
        "capacity": 100, "ticket_price": 5.0,
        "bar_sales": 1380.0, "food_sales": 240.0,
        "promo_spend": 65.0, "attendance": 52, "peak_occupancy": 46,
    },
    {
        "event_name": "[TEST] Open Mic Night",
        "event_type": "open_mic",
        "capacity": 100, "ticket_price": 0.0,
        "bar_sales": 640.0, "food_sales": 132.0,
        "promo_spend": 45.0, "attendance": 41, "peak_occupancy": 36,
    },
    {
        "event_name": "[TEST] Comedy Night",
        "event_type": "comedy",
        "capacity": 100, "ticket_price": 12.0,
        "bar_sales": 2325.0, "food_sales": 395.0,
        "promo_spend": 135.0, "attendance": 82, "peak_occupancy": 74,
    },
    {
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3210.0, "food_sales": 412.0,
        "promo_spend": 285.0, "attendance": 94, "peak_occupancy": 91,
    },
    {
        "event_name": "[TEST] Acoustic Night",
        "event_type": "live_music",
        "capacity": 100, "ticket_price": 0.0,
        "bar_sales": 940.0, "food_sales": 290.0,
        "promo_spend": 58.0, "attendance": 48, "peak_occupancy": 44,
    },
    {
        "event_name": "[TEST] Friday Live Jazz",
        "event_type": "live_music",
        "capacity": 100, "ticket_price": 10.0,
        "bar_sales": 2255.0, "food_sales": 368.0,
        "promo_spend": 158.0, "attendance": 83, "peak_occupancy": 72,
    },
    {
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3445.0, "food_sales": 432.0,
        "promo_spend": 310.0, "attendance": 97, "peak_occupancy": 95,
    },
    {
        "event_name": "[TEST] Wine & Spirits Tasting",
        "event_type": "tasting",
        "capacity": 100, "ticket_price": 25.0,
        "bar_sales": 1418.0, "food_sales": 1675.0,
        "promo_spend": 100.0, "attendance": 62, "peak_occupancy": 58,
    },
]

_OPTIMIZER_ACTUAL_TEMPLATES = [
    {
        "event_name": "[TEST] Comedy Night",
        "event_type": "comedy",
        "capacity": 100, "ticket_price": 12.0,
        "bar_sales": 2510.0, "food_sales": 390.0,
        "promo_spend": 130.0, "attendance": 84, "peak_occupancy": 76,
    },
    {
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3050.0, "food_sales": 395.0,
        "promo_spend": 295.0, "attendance": 92, "peak_occupancy": 89,
    },
]


def _windows(today: date | None = None) -> dict:
    """Return rolling 30/60-day windows anchored on today."""
    today = today or date.today()
    return {
        "today": today,
        "current_start": today - timedelta(days=30),
        "current_end": today - timedelta(days=1),
        "prior_start": today - timedelta(days=60),
        "prior_end": today - timedelta(days=31),
        "prev_week_monday": today - timedelta(days=today.weekday() + 7),
    }


def _dow(d: date) -> str:
    return d.strftime("%A")


def _evenly_spaced_dates(start: date, end: date, count: int, *, exclude: set[date] | None = None) -> list[date]:
    """Pick `count` unique dates spread across [start, end], skipping excluded days."""
    exclude = exclude or set()
    available = [start + timedelta(days=i) for i in range((end - start).days + 1) if start + timedelta(days=i) not in exclude]
    if count <= 0 or not available:
        return []
    if count >= len(available):
        return available
    if count == 1:
        return [available[-1]]
    step = (len(available) - 1) / (count - 1)
    return [available[round(i * step)] for i in range(count)]


def _prior_test_end(prior_end: date) -> date:
    """Prior-window test events stop before real sample CSV overlap (May 1)."""
    return min(prior_end, REAL_SAMPLE_END.replace(day=1) - timedelta(days=1))


def _current_test_start(current_start: date) -> date:
    """Current-window test events start after real sample CSV ends."""
    return max(current_start, REAL_SAMPLE_END + timedelta(days=1))


def build_test_events(today: date | None = None) -> tuple[list[dict], dict]:
    """
    Build dated test events and the optimizer schedule for last week demo.
    Returns (events, optimizer_week_dict).
    """
    w = _windows(today)
    prior_end = _prior_test_end(w["prior_end"])
    current_start = _current_test_start(w["current_start"])
    current_end = w["current_end"]

    prev_monday = w["prev_week_monday"]
    demo_fri = prev_monday + timedelta(days=4)
    demo_sat = prev_monday + timedelta(days=5)
    demo_sun = prev_monday + timedelta(days=6)
    reserved = {demo_fri, demo_sat}

    prior_dates = _evenly_spaced_dates(w["prior_start"], prior_end, len(_PRIOR_TEMPLATES))
    current_dates = _evenly_spaced_dates(
        current_start, current_end, len(_CURRENT_TEMPLATES), exclude=reserved
    )

    events: list[dict] = []
    for template, d in zip(_PRIOR_TEMPLATES, prior_dates):
        events.append({**template, "date": d.isoformat(), "day_of_week": _dow(d)})
    for template, d in zip(_CURRENT_TEMPLATES, current_dates):
        events.append({**template, "date": d.isoformat(), "day_of_week": _dow(d)})

    for template, d in zip(_OPTIMIZER_ACTUAL_TEMPLATES, (demo_fri, demo_sat)):
        events.append({**template, "date": d.isoformat(), "day_of_week": _dow(d)})

    optimizer_week = {
        "week_start": prev_monday.isoformat(),
        "events": [
            {
                "date": demo_fri.isoformat(),
                "day_of_week": _dow(demo_fri),
                "event_type": "comedy",
                "display_name": "Comedy Night",
                "projected_revenue": 2340,
                "key_factor": "Trending up, strong Friday draw",
            },
            {
                "date": demo_sat.isoformat(),
                "day_of_week": _dow(demo_sat),
                "event_type": "dj",
                "display_name": "DJ Night",
                "projected_revenue": 3450,
                "key_factor": "Highest revenue type, 90%+ capacity record",
            },
            {
                "date": demo_sun.isoformat(),
                "day_of_week": _dow(demo_sun),
                "event_type": "tasting",
                "display_name": "Wine & Spirits Tasting",
                "projected_revenue": 2890,
                "key_factor": "Top avg spend at $51/guest",
            },
        ],
    }

    return events, optimizer_week


# ---------------------------------------------------------------------------
# Seed / purge helpers
# ---------------------------------------------------------------------------

def _test_event_ids() -> list[str]:
    """Return event_ids of all [TEST] rows currently in the DB."""
    df = load_events()
    mask = df["event_name"].str.startswith("[TEST]")
    return df.loc[mask, "event_id"].tolist()


def seed(force: bool = False) -> None:
    existing = load_events()
    if existing["event_name"].str.startswith("[TEST]").any() and not force:
        count = existing["event_name"].str.startswith("[TEST]").sum()
        print(f"Test data already present ({count} events). Run --reseed or --purge first.")
        return

    test_events, optimizer_week = build_test_events()
    w = _windows()

    for event in test_events:
        insert_event(event)

    save_optimizer_week(
        optimizer_week["week_start"],
        json.dumps(optimizer_week),
    )

    in_current = sum(
        1 for e in test_events
        if w["current_start"] <= date.fromisoformat(e["date"]) <= w["today"]
    )
    print(f"✓ Seeded {len(test_events)} test events into the database.")
    print(
        f"  Windows: prior {w['prior_start']} – {w['prior_end']} | "
        f"current {w['current_start']} – {w['today']} ({in_current} events in last 30d)"
    )
    print(f"✓ Seeded test optimizer schedule for week of {optimizer_week['week_start']}.")
    print("  Run --purge to remove them before deployment.")


def purge() -> None:
    _, optimizer_week = build_test_events()
    week_start = optimizer_week["week_start"]

    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM events WHERE event_name LIKE '[TEST]%'")
                deleted = cur.rowcount
                cur.execute(
                    "DELETE FROM optimizer_schedule WHERE week_start = %s",
                    (week_start,),
                )
            conn.commit()
        finally:
            conn.close()
    else:
        from database.db import _init_sqlite
        _init_sqlite()
        db_path = PROJECT_ROOT / "data" / "venue.db"
        conn = sqlite3.connect(db_path)
        try:
            cur = conn.execute("DELETE FROM events WHERE event_name LIKE '[TEST]%'")
            deleted = cur.rowcount
            conn.execute(
                "DELETE FROM optimizer_schedule WHERE week_start = ?",
                (week_start,),
            )
            conn.commit()
        finally:
            conn.close()

    print(f"✓ Removed {deleted} test event(s) from the database.")


def status() -> None:
    df = load_events()
    test_df = df[df["event_name"].str.startswith("[TEST]")]
    real_df = df[~df["event_name"].str.startswith("[TEST]")]
    w = _windows()
    print(f"Real events : {len(real_df)}")
    print(f"Test events : {len(test_df)}")
    print(
        f"Date windows (as of {w['today']}): "
        f"current {w['current_start']} – {w['today']} | "
        f"prior {w['prior_start']} – {w['prior_end']}"
    )
    if not test_df.empty:
        test_df = test_df.copy()
        test_df["date"] = test_df["date"].astype(str)
        in_30d = test_df[
            test_df["date"].ge(str(w["current_start"]))
            & test_df["date"].le(str(w["today"]))
        ]
        print(f"In last 30 days: {len(in_30d)} test event(s)")
        print("\nTest event dates:")
        for _, row in test_df[["event_id", "date", "event_name"]].iterrows():
            print(f"  {row['event_id']}  {row['date']}  {row['event_name']}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Manage test-phase seed data.")
    parser.add_argument("--purge",  action="store_true", help="Remove all [TEST] events")
    parser.add_argument("--reseed", action="store_true", help="Purge then seed with fresh dates")
    parser.add_argument("--status", action="store_true", help="Show current test event count")
    args = parser.parse_args()

    if args.purge:
        purge()
    elif args.reseed:
        purge()
        seed(force=True)
    elif args.status:
        status()
    else:
        seed()
