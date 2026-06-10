"""
database/db.py
--------------
Data-access layer for the Venue Intelligence app.

DATA SOURCE PRIORITY:
  1. Postgres / Supabase — used when DATABASE_URL env var is set (Streamlit Cloud).
  2. SQLite (data/venue.db)  — used for all local runs. Auto-created and seeded
     from sample CSVs on first launch.

PUBLIC API (what the agents call):
  load_events()   → DataFrame
  load_sales()    → DataFrame
  load_traffic()  → DataFrame
  insert_event()  → None  (called by the dashboard form)
"""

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
# Backend detection
# ---------------------------------------------------------------------------

def _use_postgres() -> bool:
    return bool(os.environ.get("DATABASE_URL"))


def _pg_conn():
    import psycopg2
    return psycopg2.connect(os.environ["DATABASE_URL"])


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

_EVENTS_COLS = (
    "event_id, date, event_name, event_type, day_of_week, "
    "capacity, ticket_price, promo_spend, bar_sales, food_sales, "
    "attendance, peak_occupancy"
)

_CREATE_OPTIMIZER_SQLITE = """
CREATE TABLE IF NOT EXISTS optimizer_schedule (
    week_start   TEXT PRIMARY KEY,
    schedule_json TEXT NOT NULL,
    generated_at TEXT DEFAULT (datetime('now'))
)
"""

_CREATE_OPTIMIZER_PG = """
CREATE TABLE IF NOT EXISTS optimizer_schedule (
    week_start    TEXT PRIMARY KEY,
    schedule_json TEXT NOT NULL,
    generated_at  TIMESTAMP DEFAULT now()
)
"""

_CREATE_SQLITE = """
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

_CREATE_PG = """
CREATE TABLE IF NOT EXISTS events (
    id             SERIAL PRIMARY KEY,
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

# ---------------------------------------------------------------------------
# Seed data (shared between both backends)
# ---------------------------------------------------------------------------

def _load_seed_rows() -> list[tuple]:
    """Merge sample CSVs into a list of row tuples matching _EVENTS_COLS order."""
    events = pd.read_csv(DATA_DIR / "sample_events.csv")
    sales = pd.read_csv(DATA_DIR / "sample_sales.csv")
    traffic = pd.read_csv(DATA_DIR / "sample_traffic.csv")

    traffic_summary = (
        traffic.groupby(["event_id", "date"])
        .agg(attendance=("entries", "sum"), peak_occupancy=("occupancy", "max"))
        .reset_index()
    )
    merged = events.merge(sales, on=["event_id", "date"], how="left")
    merged = merged.merge(traffic_summary, on=["event_id", "date"], how="left")
    merged = merged.fillna(0)

    return [
        (
            row["event_id"], row["date"], row["event_name"], row["event_type"],
            row["day_of_week"], int(row["capacity"]), float(row["ticket_price"]),
            float(row["promo_spend"]), float(row["bar_sales"]),
            float(row["food_sales"]), int(row["attendance"]),
            int(row["peak_occupancy"]),
        )
        for _, row in merged.iterrows()
    ]


# ---------------------------------------------------------------------------
# SQLite init + seed
# ---------------------------------------------------------------------------

def _init_sqlite() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(_CREATE_SQLITE)
        conn.execute(_CREATE_OPTIMIZER_SQLITE)
        conn.commit()
        if conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0:
            _seed_sqlite(conn)
    finally:
        conn.close()


def _seed_sqlite(conn: sqlite3.Connection) -> None:
    try:
        rows = _load_seed_rows()
    except FileNotFoundError:
        return
    for row in rows:
        conn.execute(
            f"INSERT OR IGNORE INTO events ({_EVENTS_COLS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            row,
        )
    conn.commit()


# ---------------------------------------------------------------------------
# Postgres init + seed
# ---------------------------------------------------------------------------

def _init_pg() -> None:
    conn = _pg_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(_CREATE_PG)
            cur.execute(_CREATE_OPTIMIZER_PG)
            cur.execute("SELECT COUNT(*) FROM events")
            count = cur.fetchone()[0]
        conn.commit()
        if count == 0:
            _seed_pg(conn)
    finally:
        conn.close()


def _seed_pg(conn) -> None:
    try:
        rows = _load_seed_rows()
    except FileNotFoundError:
        return
    with conn.cursor() as cur:
        for row in rows:
            cur.execute(
                f"INSERT INTO events ({_EVENTS_COLS}) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (event_id) DO NOTHING",
                row,
            )
    conn.commit()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _next_event_id() -> str:
    if _use_postgres():
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM events")
                count = cur.fetchone()[0]
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(DB_PATH)
        try:
            count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        finally:
            conn.close()
    return f"E{count + 1:03d}"


def _query(sql: str) -> pd.DataFrame:
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                cols = [d[0] for d in cur.description]
                return pd.DataFrame(cur.fetchall(), columns=cols)
        finally:
            conn.close()
    else:
        _init_sqlite()
        return pd.read_sql(sql, sqlite3.connect(DB_PATH))


# ---------------------------------------------------------------------------
# Public write
# ---------------------------------------------------------------------------

def insert_event(data: dict) -> None:
    row = (
        _next_event_id(),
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
    )

    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO events ({_EVENTS_COLS}) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    row,
                )
            conn.commit()
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                f"INSERT INTO events ({_EVENTS_COLS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                row,
            )
            conn.commit()
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# Public loaders
# ---------------------------------------------------------------------------

def load_events() -> pd.DataFrame:
    return _query(
        "SELECT event_id, date, event_name, event_type, day_of_week, "
        "capacity, ticket_price, promo_spend FROM events ORDER BY date"
    )


def load_sales() -> pd.DataFrame:
    return _query(
        "SELECT event_id, date, bar_sales, food_sales FROM events ORDER BY date"
    )


def load_traffic() -> pd.DataFrame:
    return _query(
        "SELECT event_id, date, 0 AS hour, attendance AS entries, "
        "peak_occupancy AS occupancy FROM events ORDER BY date"
    )


# ---------------------------------------------------------------------------
# Hourly headcount
# ---------------------------------------------------------------------------

def insert_headcount(event_id: str, recorded_at: str, visitor_count: int, queue_length: int = 0) -> None:
    if _use_postgres():
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO hourly_headcount (event_id, recorded_at, visitor_count, queue_length) "
                    "VALUES (%s, %s, %s, %s)",
                    (event_id, recorded_at, visitor_count, queue_length),
                )
            conn.commit()
        finally:
            conn.close()


def load_headcount(date: str) -> pd.DataFrame:
    if _use_postgres():
        return _query(
            f"SELECT event_id, recorded_at, visitor_count, queue_length "
            f"FROM hourly_headcount "
            f"WHERE DATE(recorded_at) = '{date}' "
            f"ORDER BY recorded_at"
        )
    return pd.DataFrame(columns=["event_id", "recorded_at", "visitor_count", "queue_length"])


# ---------------------------------------------------------------------------
# Daily reports
# ---------------------------------------------------------------------------

def save_daily_report(report_date: str, metrics: dict, report_text: str) -> None:
    import json
    if _use_postgres():
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO daily_reports (report_date, metrics, report_text) "
                    "VALUES (%s, %s, %s) "
                    "ON CONFLICT (report_date) DO UPDATE "
                    "SET metrics = EXCLUDED.metrics, report_text = EXCLUDED.report_text, "
                    "generated_at = now()",
                    (report_date, json.dumps(metrics), report_text),
                )
            conn.commit()
        finally:
            conn.close()


def load_daily_reports(limit: int = 30) -> pd.DataFrame:
    if _use_postgres():
        return _query(
            f"SELECT report_date, metrics, report_text, generated_at "
            f"FROM daily_reports ORDER BY report_date DESC LIMIT {limit}"
        )
    return pd.DataFrame(columns=["report_date", "metrics", "report_text", "generated_at"])


def load_latest_daily_report() -> dict | None:
    if _use_postgres():
        df = _query(
            "SELECT report_date, metrics, report_text, generated_at "
            "FROM daily_reports ORDER BY report_date DESC LIMIT 1"
        )
        if df.empty:
            return None
        row = df.iloc[0]
        return {
            "report_date": row["report_date"],
            "metrics": row["metrics"],
            "report_text": row["report_text"],
            "generated_at": row["generated_at"],
        }
    return None


# ---------------------------------------------------------------------------
# Optimizer schedule
# ---------------------------------------------------------------------------

def save_optimizer_week(week_start: str, schedule_json: str) -> None:
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO optimizer_schedule (week_start, schedule_json) "
                    "VALUES (%s, %s) "
                    "ON CONFLICT (week_start) DO UPDATE "
                    "SET schedule_json = EXCLUDED.schedule_json, generated_at = now()",
                    (week_start, schedule_json),
                )
            conn.commit()
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO optimizer_schedule (week_start, schedule_json) "
                "VALUES (?, ?)",
                (week_start, schedule_json),
            )
            conn.commit()
        finally:
            conn.close()


def load_optimizer_weeks(week_starts: list[str]) -> dict[str, dict]:
    """Return {week_start: schedule_dict} for any stored weeks in the list."""
    import json as _json
    if not week_starts:
        return {}
    placeholders = ",".join("?" * len(week_starts)) if not _use_postgres() else ",".join(["%s"] * len(week_starts))
    sql = f"SELECT week_start, schedule_json FROM optimizer_schedule WHERE week_start IN ({placeholders})"

    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, week_starts)
                rows = cur.fetchall()
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            rows = conn.execute(sql, week_starts).fetchall()
        finally:
            conn.close()

    return {row[0]: _json.loads(row[1]) for row in rows}


def load_events_in_range(start_date: str, end_date: str) -> pd.DataFrame:
    return _query(
        f"SELECT event_id, date, event_name, event_type, day_of_week, "
        f"attendance, peak_occupancy, bar_sales, food_sales "
        f"FROM events WHERE date >= '{start_date}' AND date <= '{end_date}' "
        f"ORDER BY date"
    )
