"""
database/db.py
--------------
Data-access layer for the Venue Intelligence app.

DATA SOURCE PRIORITY:
  1. SQLite  (data/venue.db)  — used for all local runs.
             Auto-created on first launch and seeded from the sample CSVs.
  2. Google Sheets             — used when SPREADSHEET_ID env var is set.
  3. CSV files                 — never used at runtime; only for seeding SQLite.

PUBLIC API (what the agents call):
  load_events()   → DataFrame
  load_sales()    → DataFrame
  load_traffic()  → DataFrame
  insert_event()  → None  (called by the dashboard form)
"""

import json
import os
import sqlite3
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "venue.db"
REPORTS_DIR = PROJECT_ROOT / "reports"

# ---------------------------------------------------------------------------
# SQLite schema
# ---------------------------------------------------------------------------
_CREATE_EVENTS_TABLE = """
CREATE TABLE IF NOT EXISTS events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id       TEXT    UNIQUE NOT NULL,
    date           TEXT    NOT NULL,
    event_name     TEXT    NOT NULL,
    event_type     TEXT    NOT NULL,
    day_of_week    TEXT    NOT NULL,
    capacity       INTEGER NOT NULL DEFAULT 100,
    ticket_price   REAL    NOT NULL DEFAULT 0,
    promo_spend    REAL    NOT NULL DEFAULT 0,
    bar_sales      REAL    NOT NULL DEFAULT 0,
    food_sales     REAL    NOT NULL DEFAULT 0,
    attendance     INTEGER NOT NULL DEFAULT 0,
    peak_occupancy INTEGER NOT NULL DEFAULT 0
)
"""


def _init_db() -> None:
    """Create the DB + table if they don't exist, then seed from CSVs if empty."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(_CREATE_EVENTS_TABLE)
        conn.commit()
        row_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        if row_count == 0:
            _seed_from_csvs(conn)
    finally:
        conn.close()


def _seed_from_csvs(conn: sqlite3.Connection) -> None:
    """
    Merge the three sample CSVs and insert as the initial dataset.
    This runs exactly once — when venue.db is first created.
    If the CSV files are missing, the DB starts empty (that's fine).
    """
    try:
        events = pd.read_csv(DATA_DIR / "sample_events.csv")
        sales = pd.read_csv(DATA_DIR / "sample_sales.csv")
        traffic = pd.read_csv(DATA_DIR / "sample_traffic.csv")
    except FileNotFoundError:
        return

    # Collapse hourly traffic to one row per event.
    traffic_summary = (
        traffic.groupby(["event_id", "date"])
        .agg(attendance=("entries", "sum"), peak_occupancy=("occupancy", "max"))
        .reset_index()
    )

    merged = events.merge(sales, on=["event_id", "date"], how="left")
    merged = merged.merge(traffic_summary, on=["event_id", "date"], how="left")
    merged = merged.fillna(0)

    for _, row in merged.iterrows():
        conn.execute(
            """INSERT OR IGNORE INTO events
               (event_id, date, event_name, event_type, day_of_week,
                capacity, ticket_price, promo_spend,
                bar_sales, food_sales, attendance, peak_occupancy)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                row["event_id"], row["date"], row["event_name"], row["event_type"],
                row["day_of_week"], int(row["capacity"]), float(row["ticket_price"]),
                float(row["promo_spend"]), float(row["bar_sales"]),
                float(row["food_sales"]), int(row["attendance"]),
                int(row["peak_occupancy"]),
            ),
        )
    conn.commit()


def _next_event_id(conn: sqlite3.Connection) -> str:
    """Auto-increment event IDs as E001, E002, …"""
    count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    return f"E{count + 1:03d}"


# ---------------------------------------------------------------------------
# Public write function (called by the dashboard form)
# ---------------------------------------------------------------------------
def insert_event(data: dict) -> None:
    """
    Persist a new event submitted via the Log Event form.

    Required keys in `data`:
        event_name, event_type, date, day_of_week, capacity,
        ticket_price, promo_spend, bar_sales, food_sales,
        attendance, peak_occupancy
    """
    _init_db()
    conn = sqlite3.connect(DB_PATH)
    try:
        event_id = _next_event_id(conn)
        conn.execute(
            """INSERT INTO events
               (event_id, date, event_name, event_type, day_of_week,
                capacity, ticket_price, promo_spend,
                bar_sales, food_sales, attendance, peak_occupancy)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                event_id,
                data["date"],
                data["event_name"],
                data["event_type"],
                data["day_of_week"],
                int(data["capacity"]),
                float(data["ticket_price"]),
                float(data["promo_spend"]),
                float(data["bar_sales"]),
                float(data["food_sales"]),
                int(data["attendance"]),
                int(data["peak_occupancy"]),
            ),
        )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Google Sheets auth (future — used when SPREADSHEET_ID env var is set)
# ---------------------------------------------------------------------------
def _sheets_client():
    creds_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not creds_json:
        raise EnvironmentError(
            "GOOGLE_SERVICE_ACCOUNT_JSON is not set. "
            "See .streamlit/secrets.toml.example for setup instructions."
        )
    import gspread
    from google.oauth2.service_account import Credentials

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets.readonly",
        "https://www.googleapis.com/auth/drive.readonly",
    ]
    creds = Credentials.from_service_account_info(json.loads(creds_json), scopes=scopes)
    return gspread.authorize(creds)


def _load_sheet(worksheet_name: str) -> pd.DataFrame:
    client = _sheets_client()
    sheet = client.open_by_key(os.environ["SPREADSHEET_ID"]).worksheet(worksheet_name)
    return pd.DataFrame(sheet.get_all_records())


# ---------------------------------------------------------------------------
# Public loaders
# ---------------------------------------------------------------------------
def _use_sheets() -> bool:
    return bool(os.environ.get("SPREADSHEET_ID"))


def load_events() -> pd.DataFrame:
    """One row per event: name, type, capacity, ticket price, promo spend."""
    if _use_sheets():
        return _load_sheet("Events")
    _init_db()
    return pd.read_sql(
        "SELECT event_id, date, event_name, event_type, day_of_week, "
        "capacity, ticket_price, promo_spend FROM events ORDER BY date",
        sqlite3.connect(DB_PATH),
    )


def load_sales() -> pd.DataFrame:
    """One row per event: bar and food sales totals."""
    if _use_sheets():
        return _load_sheet("Sales")
    _init_db()
    return pd.read_sql(
        "SELECT event_id, date, bar_sales, food_sales FROM events ORDER BY date",
        sqlite3.connect(DB_PATH),
    )


def load_traffic() -> pd.DataFrame:
    """
    Returns one row per event with attendance and peak occupancy.
    Column names match the CSV schema so the agent's groupby/agg is unchanged.
    """
    if _use_sheets():
        return _load_sheet("Traffic")
    _init_db()
    return pd.read_sql(
        "SELECT event_id, date, 0 AS hour, attendance AS entries, "
        "peak_occupancy AS occupancy FROM events ORDER BY date",
        sqlite3.connect(DB_PATH),
    )
