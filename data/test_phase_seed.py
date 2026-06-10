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

Covers two 30-day trend windows relative to 2026-06-08:
  prior window  → April 10 – May 8   (30–60 days ago)
  current window → May 26 – June 7   (last 30 days, after real sample data)

Values are parameterised baselines with hard-coded realistic deviations
(±5–18%) to mimic organic night-to-night variance without true randomness,
so the dataset is deterministic and reproducible.

USAGE:
    python data/test_phase_seed.py           # seed (skips if already present)
    python data/test_phase_seed.py --purge   # remove all [TEST] rows
    python data/test_phase_seed.py --status  # show current count
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from database.db import insert_event, load_events, save_optimizer_week, _use_postgres, _pg_conn, _init_pg

# ---------------------------------------------------------------------------
# Test events
# Each value is hand-tuned to reflect realistic variance around these
# per-type baselines (approximate):
#   DJ Night Sat   : attendance 93, bar $3100, food $400, promo $275
#   Live Jazz Fri  : attendance 80, bar $2050, food $340, promo $145
#   Comedy Fri     : attendance 78, bar $2100, food $365, promo $120
#   Trivia Fri     : attendance 68, bar $1850, food $310, promo $78
#   Trivia weekday : attendance 50, bar $1330, food $230, promo $62
#   Wine Tasting   : attendance 58, bar $1330, food $1580, promo $95
#   Open Mic       : attendance 38, bar $590,  food $115, promo $40
#   Acoustic Sun   : attendance 44, bar $870,  food $270, promo $52
# ---------------------------------------------------------------------------

TEST_EVENTS = [
    # ── April — prior window (April 10 – April 30) ─────────────────────────

    {   # Friday, moderate jazz crowd
        "event_name": "[TEST] Friday Live Jazz",
        "event_type": "live_music",
        "date": "2026-04-10",
        "day_of_week": "Friday",
        "capacity": 100, "ticket_price": 10.0,
        "bar_sales": 1980.0, "food_sales": 310.0,
        "promo_spend": 140.0, "attendance": 76, "peak_occupancy": 64,
    },
    {   # Saturday DJ — strong night, near cap
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "date": "2026-04-11",
        "day_of_week": "Saturday",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 2850.0, "food_sales": 375.0,
        "promo_spend": 255.0, "attendance": 88, "peak_occupancy": 85,
    },
    {   # Sunday acoustic, lighter crowd
        "event_name": "[TEST] Sunday Acoustic Session",
        "event_type": "live_music",
        "date": "2026-04-12",
        "day_of_week": "Sunday",
        "capacity": 100, "ticket_price": 0.0,
        "bar_sales": 840.0, "food_sales": 255.0,
        "promo_spend": 50.0, "attendance": 42, "peak_occupancy": 38,
    },
    {   # Friday comedy — good turnout
        "event_name": "[TEST] Comedy Night",
        "event_type": "comedy",
        "date": "2026-04-17",
        "day_of_week": "Friday",
        "capacity": 100, "ticket_price": 12.0,
        "bar_sales": 1995.0, "food_sales": 345.0,
        "promo_spend": 115.0, "attendance": 74, "peak_occupancy": 68,
    },
    {   # Saturday DJ — record week, cap exceeded headcount
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "date": "2026-04-18",
        "day_of_week": "Saturday",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3295.0, "food_sales": 415.0,
        "promo_spend": 300.0, "attendance": 96, "peak_occupancy": 93,
    },
    {   # Sunday wine tasting — premium spend, intimate
        "event_name": "[TEST] Wine & Spirits Tasting",
        "event_type": "tasting",
        "date": "2026-04-19",
        "day_of_week": "Sunday",
        "capacity": 100, "ticket_price": 25.0,
        "bar_sales": 1280.0, "food_sales": 1520.0,
        "promo_spend": 90.0, "attendance": 54, "peak_occupancy": 50,
    },
    {   # Friday trivia — solid mid-range
        "event_name": "[TEST] Trivia Night",
        "event_type": "trivia",
        "date": "2026-04-24",
        "day_of_week": "Friday",
        "capacity": 100, "ticket_price": 5.0,
        "bar_sales": 1740.0, "food_sales": 295.0,
        "promo_spend": 75.0, "attendance": 65, "peak_occupancy": 57,
    },
    {   # Saturday DJ — consistent performer
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "date": "2026-04-25",
        "day_of_week": "Saturday",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3050.0, "food_sales": 388.0,
        "promo_spend": 260.0, "attendance": 91, "peak_occupancy": 87,
    },
    {   # Sunday open mic — weakest night type
        "event_name": "[TEST] Open Mic Night",
        "event_type": "open_mic",
        "date": "2026-04-26",
        "day_of_week": "Sunday",
        "capacity": 100, "ticket_price": 0.0,
        "bar_sales": 520.0, "food_sales": 108.0,
        "promo_spend": 35.0, "attendance": 34, "peak_occupancy": 30,
    },
    {   # Thursday trivia — weeknight drag on attendance
        "event_name": "[TEST] Trivia Night",
        "event_type": "trivia",
        "date": "2026-04-30",
        "day_of_week": "Thursday",
        "capacity": 100, "ticket_price": 5.0,
        "bar_sales": 1280.0, "food_sales": 225.0,
        "promo_spend": 60.0, "attendance": 48, "peak_occupancy": 42,
    },

    # ── May 1–8 overlap: real sample data already present in this window ──
    # (no test events added May 1–24 to avoid duplicate confusion)

    # ── Late May / June — current window (May 26 – June 7) ─────────────────

    {   # Tuesday trivia — mid-week, below-average draw
        "event_name": "[TEST] Trivia Night",
        "event_type": "trivia",
        "date": "2026-05-26",
        "day_of_week": "Tuesday",
        "capacity": 100, "ticket_price": 5.0,
        "bar_sales": 1380.0, "food_sales": 240.0,
        "promo_spend": 65.0, "attendance": 52, "peak_occupancy": 46,
    },
    {   # Thursday open mic — soft night
        "event_name": "[TEST] Open Mic Night",
        "event_type": "open_mic",
        "date": "2026-05-28",
        "day_of_week": "Thursday",
        "capacity": 100, "ticket_price": 0.0,
        "bar_sales": 640.0, "food_sales": 132.0,
        "promo_spend": 45.0, "attendance": 41, "peak_occupancy": 36,
    },
    {   # Friday comedy — slight uptick vs April
        "event_name": "[TEST] Comedy Night",
        "event_type": "comedy",
        "date": "2026-05-29",
        "day_of_week": "Friday",
        "capacity": 100, "ticket_price": 12.0,
        "bar_sales": 2325.0, "food_sales": 395.0,
        "promo_spend": 135.0, "attendance": 82, "peak_occupancy": 74,
    },
    {   # Saturday DJ — strong Memorial Day weekend
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "date": "2026-05-30",
        "day_of_week": "Saturday",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3210.0, "food_sales": 412.0,
        "promo_spend": 285.0, "attendance": 94, "peak_occupancy": 91,
    },
    {   # Thursday acoustic — chill pre-weekend
        "event_name": "[TEST] Acoustic Night",
        "event_type": "live_music",
        "date": "2026-06-04",
        "day_of_week": "Thursday",
        "capacity": 100, "ticket_price": 0.0,
        "bar_sales": 940.0, "food_sales": 290.0,
        "promo_spend": 58.0, "attendance": 48, "peak_occupancy": 44,
    },
    {   # Friday jazz — rebounding after mid-May dip
        "event_name": "[TEST] Friday Live Jazz",
        "event_type": "live_music",
        "date": "2026-06-05",
        "day_of_week": "Friday",
        "capacity": 100, "ticket_price": 10.0,
        "bar_sales": 2255.0, "food_sales": 368.0,
        "promo_spend": 158.0, "attendance": 83, "peak_occupancy": 72,
    },
    {   # Saturday DJ — best night of current window
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "date": "2026-06-06",
        "day_of_week": "Saturday",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3445.0, "food_sales": 432.0,
        "promo_spend": 310.0, "attendance": 97, "peak_occupancy": 95,
    },
    {   # Sunday wine tasting — premium end to the window
        "event_name": "[TEST] Wine & Spirits Tasting",
        "event_type": "tasting",
        "date": "2026-06-07",
        "day_of_week": "Sunday",
        "capacity": 100, "ticket_price": 25.0,
        "bar_sales": 1418.0, "food_sales": 1675.0,
        "promo_spend": 100.0, "attendance": 62, "peak_occupancy": 58,
    },

    # ── Current week (June 8–14) — actual vs. predicted demo ────────────────
    # ⚠ TESTING PHASE — matches the TEST_OPTIMIZER_WEEK schedule below.
    # These two events land on predicted dates so the optimizer tab shows
    # an actual vs. predicted comparison immediately after seeding.
    {
        "event_name": "[TEST] Comedy Night",
        "event_type": "comedy",
        "date": "2026-06-12",
        "day_of_week": "Friday",
        "capacity": 100, "ticket_price": 12.0,
        "bar_sales": 2510.0, "food_sales": 390.0,
        "promo_spend": 130.0, "attendance": 84, "peak_occupancy": 76,
    },
    {
        "event_name": "[TEST] Saturday DJ Night",
        "event_type": "dj",
        "date": "2026-06-13",
        "day_of_week": "Saturday",
        "capacity": 100, "ticket_price": 15.0,
        "bar_sales": 3050.0, "food_sales": 395.0,
        "promo_spend": 295.0, "attendance": 92, "peak_occupancy": 89,
    },
]

# ---------------------------------------------------------------------------
# Test optimizer schedule — week of June 8
# Predicts the two events above so the actual vs. predicted panel populates.
# ⚠ TESTING PHASE — remove with --purge before final deployment.
# ---------------------------------------------------------------------------
TEST_OPTIMIZER_WEEK = {
    "week_start": "2026-06-08",
    "events": [
        {
            "date": "2026-06-12",
            "day_of_week": "Friday",
            "event_type": "comedy",
            "display_name": "Comedy Night",
            "projected_revenue": 2340,
            "key_factor": "Trending up, strong Friday draw",
        },
        {
            "date": "2026-06-13",
            "day_of_week": "Saturday",
            "event_type": "dj",
            "display_name": "DJ Night",
            "projected_revenue": 3450,
            "key_factor": "Highest revenue type, 90%+ capacity record",
        },
        {
            "date": "2026-06-14",
            "day_of_week": "Sunday",
            "event_type": "tasting",
            "display_name": "Wine & Spirits Tasting",
            "projected_revenue": 2890,
            "key_factor": "Top avg spend at $51/guest",
        },
    ],
}


# ---------------------------------------------------------------------------
# Seed / purge helpers
# ---------------------------------------------------------------------------

def _test_event_ids() -> list[str]:
    """Return event_ids of all [TEST] rows currently in the DB."""
    df = load_events()
    mask = df["event_name"].str.startswith("[TEST]")
    return df.loc[mask, "event_id"].tolist()


def seed() -> None:
    existing = load_events()
    if existing["event_name"].str.startswith("[TEST]").any():
        count = existing["event_name"].str.startswith("[TEST]").sum()
        print(f"Test data already present ({count} events). Run --purge first to re-seed.")
        return

    for event in TEST_EVENTS:
        insert_event(event)

    # Seed the test optimizer schedule so actual vs. predicted demo works immediately
    save_optimizer_week(
        TEST_OPTIMIZER_WEEK["week_start"],
        json.dumps(TEST_OPTIMIZER_WEEK),
    )

    print(f"✓ Seeded {len(TEST_EVENTS)} test events into the database.")
    print("✓ Seeded test optimizer schedule for week of 2026-06-08.")
    print("  Run --purge to remove them before deployment.")


def purge() -> None:
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM events WHERE event_name LIKE '[TEST]%'")
                deleted = cur.rowcount
                cur.execute(
                    "DELETE FROM optimizer_schedule WHERE week_start = %s",
                    (TEST_OPTIMIZER_WEEK["week_start"],),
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
                (TEST_OPTIMIZER_WEEK["week_start"],),
            )
            conn.commit()
        finally:
            conn.close()

    print(f"✓ Removed {deleted} test event(s) from the database.")


def status() -> None:
    df = load_events()
    test_df = df[df["event_name"].str.startswith("[TEST]")]
    real_df = df[~df["event_name"].str.startswith("[TEST]")]
    print(f"Real events : {len(real_df)}")
    print(f"Test events : {len(test_df)}")
    if not test_df.empty:
        print("\nTest event dates:")
        for _, row in test_df[["event_id", "date", "event_name"]].iterrows():
            print(f"  {row['event_id']}  {row['date']}  {row['event_name']}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Manage test-phase seed data.")
    parser.add_argument("--purge",  action="store_true", help="Remove all [TEST] events")
    parser.add_argument("--status", action="store_true", help="Show current test event count")
    args = parser.parse_args()

    if args.purge:
        purge()
    elif args.status:
        status()
    else:
        seed()
