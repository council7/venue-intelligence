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

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from app.utils.config import get_secret

logger = logging.getLogger(__name__)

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
    return bool(get_secret("DATABASE_URL"))


def _pg_conn():
    import psycopg2

    url = get_secret("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg2.connect(url)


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

_CREATE_DAILY_REPORTS_SQLITE = """
CREATE TABLE IF NOT EXISTS daily_reports (
    report_date  TEXT PRIMARY KEY,
    metrics      TEXT NOT NULL,
    report_text  TEXT NOT NULL,
    generated_at TEXT DEFAULT (datetime('now'))
)
"""

_CREATE_DAILY_REPORTS_PG = """
CREATE TABLE IF NOT EXISTS daily_reports (
    report_date  TEXT PRIMARY KEY,
    metrics      JSONB NOT NULL,
    report_text  TEXT NOT NULL,
    generated_at TIMESTAMP DEFAULT now()
)
"""

_CREATE_HEADCOUNT_SQLITE = """
CREATE TABLE IF NOT EXISTS hourly_headcount (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id       TEXT NOT NULL,
    recorded_at    TEXT NOT NULL,
    visitor_count  INTEGER NOT NULL DEFAULT 0,
    queue_length   INTEGER NOT NULL DEFAULT 0
)
"""

_CREATE_HEADCOUNT_PG = """
CREATE TABLE IF NOT EXISTS hourly_headcount (
    id             SERIAL PRIMARY KEY,
    event_id       TEXT NOT NULL,
    recorded_at    TIMESTAMP NOT NULL,
    visitor_count  INTEGER NOT NULL DEFAULT 0,
    queue_length   INTEGER NOT NULL DEFAULT 0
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
    peak_occupancy INTEGER NOT NULL DEFAULT 0,
    transactions   INTEGER NOT NULL DEFAULT 0,
    toast_synced_at TEXT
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
    peak_occupancy INTEGER NOT NULL DEFAULT 0,
    transactions   INTEGER NOT NULL DEFAULT 0,
    toast_synced_at TIMESTAMP
)
"""

_TOAST_COLUMN_MIGRATIONS_SQLITE = (
    "ALTER TABLE events ADD COLUMN transactions INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE events ADD COLUMN toast_synced_at TEXT",
)

_TOAST_COLUMN_MIGRATIONS_PG = (
    "ALTER TABLE events ADD COLUMN IF NOT EXISTS transactions INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE events ADD COLUMN IF NOT EXISTS toast_synced_at TIMESTAMP",
)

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
# Schema migrations
# ---------------------------------------------------------------------------

def _ensure_toast_columns_sqlite(conn: sqlite3.Connection) -> None:
    existing = {row[1] for row in conn.execute("PRAGMA table_info(events)").fetchall()}
    for sql in _TOAST_COLUMN_MIGRATIONS_SQLITE:
        column = sql.split("ADD COLUMN", 1)[1].strip().split()[0]
        if column not in existing:
            conn.execute(sql)
            existing.add(column)


def _ensure_toast_columns_pg(conn) -> None:
    with conn.cursor() as cur:
        for sql in _TOAST_COLUMN_MIGRATIONS_PG:
            cur.execute(sql)


# ---------------------------------------------------------------------------
# SQLite init + seed
# ---------------------------------------------------------------------------

def _init_sqlite() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(_CREATE_SQLITE)
        conn.execute(_CREATE_OPTIMIZER_SQLITE)
        conn.execute(_CREATE_DAILY_REPORTS_SQLITE)
        conn.execute(_CREATE_HEADCOUNT_SQLITE)
        _ensure_toast_columns_sqlite(conn)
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

def _ensure_pg_schema(conn) -> None:
    """Create tables when the connection role allows DDL (owner/dev role)."""
    try:
        with conn.cursor() as cur:
            cur.execute(_CREATE_PG)
            cur.execute(_CREATE_OPTIMIZER_PG)
            cur.execute(_CREATE_DAILY_REPORTS_PG)
            cur.execute(_CREATE_HEADCOUNT_PG)
        _ensure_toast_columns_pg(conn)
        conn.commit()
    except Exception as exc:
        conn.rollback()
        logger.debug("Skipping Postgres DDL (restricted role or schema exists): %s", exc)


def _init_pg() -> None:
    conn = _pg_conn()
    try:
        _ensure_pg_schema(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM events")
            count = cur.fetchone()[0]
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

def _max_event_num(event_ids: list[str]) -> int:
    """Highest numeric suffix among IDs like E001, E002, …"""
    max_num = 0
    for eid in event_ids:
        if len(eid) > 1 and eid[0] == "E" and eid[1:].isdigit():
            max_num = max(max_num, int(eid[1:]))
    return max_num


def _next_event_id() -> str:
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT event_id FROM events WHERE event_id LIKE 'E%'")
                rows = [r[0] for r in cur.fetchall()]
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            rows = [
                r[0]
                for r in conn.execute(
                    "SELECT event_id FROM events WHERE event_id LIKE 'E%'"
                ).fetchall()
            ]
        finally:
            conn.close()
    return f"E{_max_event_num(rows) + 1:03d}"


def _query(sql: str, params: tuple | list | None = None) -> pd.DataFrame:
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params or ())
                cols = [d[0] for d in cur.description]
                return pd.DataFrame(cur.fetchall(), columns=cols)
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            if params:
                return pd.read_sql(sql, conn, params=params)
            return pd.read_sql(sql, conn)
        finally:
            conn.close()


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
        "capacity, ticket_price, promo_spend, attendance, peak_occupancy "
        "FROM events ORDER BY date"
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
        _init_pg()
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
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                "INSERT INTO hourly_headcount (event_id, recorded_at, visitor_count, queue_length) "
                "VALUES (?, ?, ?, ?)",
                (event_id, recorded_at, visitor_count, queue_length),
            )
            conn.commit()
        finally:
            conn.close()


def load_headcount(date: str) -> pd.DataFrame:
    if _use_postgres():
        return _query(
            "SELECT event_id, recorded_at, visitor_count, queue_length "
            "FROM hourly_headcount "
            "WHERE DATE(recorded_at) = %s "
            "ORDER BY recorded_at",
            params=(date,),
        )
    _init_sqlite()
    return _query(
        "SELECT event_id, recorded_at, visitor_count, queue_length "
        "FROM hourly_headcount "
        "WHERE date(recorded_at) = ? "
        "ORDER BY recorded_at",
        params=(date,),
    )


# ---------------------------------------------------------------------------
# Daily reports
# ---------------------------------------------------------------------------

def save_daily_report(report_date: str, metrics: dict, report_text: str) -> None:
    import json
    metrics_json = json.dumps(metrics)
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO daily_reports (report_date, metrics, report_text) "
                    "VALUES (%s, %s, %s) "
                    "ON CONFLICT (report_date) DO UPDATE "
                    "SET metrics = EXCLUDED.metrics, report_text = EXCLUDED.report_text, "
                    "generated_at = now()",
                    (report_date, metrics_json, report_text),
                )
            conn.commit()
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO daily_reports (report_date, metrics, report_text) "
                "VALUES (?, ?, ?)",
                (report_date, metrics_json, report_text),
            )
            conn.commit()
        finally:
            conn.close()


def load_daily_reports(limit: int = 30) -> pd.DataFrame:
    if _use_postgres():
        return _query(
            "SELECT report_date, metrics, report_text, generated_at "
            "FROM daily_reports ORDER BY report_date DESC LIMIT %s",
            params=(limit,),
        )
    return _query(
        "SELECT report_date, metrics, report_text, generated_at "
        "FROM daily_reports ORDER BY report_date DESC LIMIT ?",
        params=(limit,),
    )


def load_latest_daily_report() -> dict | None:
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
    if _use_postgres():
        sql = (
            "SELECT event_id, date, event_name, event_type, day_of_week, "
            "attendance, peak_occupancy, bar_sales, food_sales "
            "FROM events WHERE date >= %s AND date <= %s ORDER BY date"
        )
    else:
        sql = (
            "SELECT event_id, date, event_name, event_type, day_of_week, "
            "attendance, peak_occupancy, bar_sales, food_sales "
            "FROM events WHERE date >= ? AND date <= ? ORDER BY date"
        )
    return _query(sql, params=(start_date, end_date))


# ---------------------------------------------------------------------------
# Toast POS sync
# ---------------------------------------------------------------------------

def _toast_sync_timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def upsert_event_sales(
    event_date: str,
    *,
    bar_sales: float,
    food_sales: float,
    transactions: int,
) -> str:
    """
    Write Toast sales for ``event_date``.

    If an event row already exists for that date, update its sales fields.
    Otherwise create a placeholder row the owner can rename in Log Event later.
    Returns the affected ``event_id``.
    """
    synced_at = _toast_sync_timestamp()

    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT event_id FROM events WHERE date = %s ORDER BY event_id LIMIT 1",
                    (event_date,),
                )
                row = cur.fetchone()
                if row:
                    event_id = row[0]
                    cur.execute(
                        "UPDATE events SET bar_sales = %s, food_sales = %s, "
                        "transactions = %s, toast_synced_at = %s WHERE event_id = %s",
                        (bar_sales, food_sales, transactions, synced_at, event_id),
                    )
                else:
                    event_id = _next_event_id()
                    day = datetime.fromisoformat(event_date).strftime("%A")
                    cur.execute(
                        f"INSERT INTO events ({_EVENTS_COLS}, transactions, toast_synced_at) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        (
                            event_id,
                            event_date,
                            f"Toast sync — {event_date}",
                            "other",
                            day,
                            100,
                            0.0,
                            0.0,
                            bar_sales,
                            food_sales,
                            0,
                            0,
                            transactions,
                            synced_at,
                        ),
                    )
            conn.commit()
            return event_id
        finally:
            conn.close()

    _init_sqlite()
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT event_id FROM events WHERE date = ? ORDER BY event_id LIMIT 1",
            (event_date,),
        ).fetchone()
        if row:
            event_id = row[0]
            conn.execute(
                "UPDATE events SET bar_sales = ?, food_sales = ?, transactions = ?, "
                "toast_synced_at = ? WHERE event_id = ?",
                (bar_sales, food_sales, transactions, synced_at, event_id),
            )
        else:
            event_id = _next_event_id()
            day = datetime.fromisoformat(event_date).strftime("%A")
            conn.execute(
                f"INSERT INTO events ({_EVENTS_COLS}, transactions, toast_synced_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    event_id,
                    event_date,
                    f"Toast sync — {event_date}",
                    "other",
                    day,
                    100,
                    0.0,
                    0.0,
                    bar_sales,
                    food_sales,
                    0,
                    0,
                    transactions,
                    synced_at,
                ),
            )
        conn.commit()
        return event_id
    finally:
        conn.close()


def load_day_transactions(event_date: str) -> int | None:
    """Sum Toast transaction count for all events on a date (usually one row)."""
    df = _query(
        "SELECT transactions FROM events WHERE date = ? ORDER BY event_id"
        if not _use_postgres()
        else "SELECT transactions FROM events WHERE date = %s ORDER BY event_id",
        params=(event_date,),
    )
    if df.empty:
        return None
    values = pd.to_numeric(df["transactions"], errors="coerce").fillna(0)
    total = int(values.sum())
    return total if total > 0 else None


def load_toast_sync_status() -> dict:
    """Summary for the Connect Toast dashboard tab."""
    if _use_postgres():
        sql = (
            "SELECT event_id, date, event_name, bar_sales, food_sales, transactions, toast_synced_at "
            "FROM events WHERE toast_synced_at IS NOT NULL "
            "ORDER BY toast_synced_at DESC"
        )
    else:
        sql = (
            "SELECT event_id, date, event_name, bar_sales, food_sales, transactions, toast_synced_at "
            "FROM events WHERE toast_synced_at IS NOT NULL AND toast_synced_at != '' "
            "ORDER BY toast_synced_at DESC"
        )
    df = _query(sql)
    if df.empty:
        return {
            "synced_nights": 0,
            "last_synced_at": None,
            "last_synced_date": None,
            "recent": df,
        }

    last_row = df.iloc[0]
    return {
        "synced_nights": len(df),
        "last_synced_at": last_row.get("toast_synced_at"),
        "last_synced_date": last_row.get("date"),
        "recent": df.head(10),
    }
