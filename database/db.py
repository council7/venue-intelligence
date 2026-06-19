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
from datetime import timedelta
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

# Daily reports (previous-night recap). Historically Postgres-only; now created
# on both backends so local SQLite dev shows the recap too.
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

# Scheduled (future) events — kept strictly separate from the actuals `events`
# table so predictions never corrupt logged metrics. Powers the "next applicable
# night" / "current week" sections; manual upload UI is a Planned Feature.
_CREATE_SCHEDULED_SQLITE = """
CREATE TABLE IF NOT EXISTS scheduled_events (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    date              TEXT NOT NULL,
    event_name        TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    day_of_week       TEXT NOT NULL,
    projected_revenue REAL    DEFAULT 0,
    projected_attendance INTEGER DEFAULT 0,
    projected_avg_spend  REAL DEFAULT 0,
    source            TEXT DEFAULT 'manual',
    created_at        TEXT DEFAULT (datetime('now')),
    UNIQUE (date, event_type)
)
"""

_CREATE_SCHEDULED_PG = """
CREATE TABLE IF NOT EXISTS scheduled_events (
    id                SERIAL PRIMARY KEY,
    date              TEXT NOT NULL,
    event_name        TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    day_of_week       TEXT NOT NULL,
    projected_revenue REAL    DEFAULT 0,
    projected_attendance INTEGER DEFAULT 0,
    projected_avg_spend  REAL DEFAULT 0,
    source            TEXT DEFAULT 'manual',
    created_at        TIMESTAMP DEFAULT now(),
    UNIQUE (date, event_type)
)
"""

# Once-per-day AI brief, keyed by the venue business date (3am-Eastern rollover).
# One structured Claude call per venue-day; persisted so it survives Streamlit
# Cloud restarts and is shared across sessions.
_CREATE_DAILY_BRIEF_SQLITE = """
CREATE TABLE IF NOT EXISTS daily_brief (
    venue_date   TEXT PRIMARY KEY,
    brief_json   TEXT NOT NULL,
    generated_at TEXT DEFAULT (datetime('now'))
)
"""

_CREATE_DAILY_BRIEF_PG = """
CREATE TABLE IF NOT EXISTS daily_brief (
    venue_date   TEXT PRIMARY KEY,
    brief_json   TEXT NOT NULL,
    generated_at TIMESTAMP DEFAULT now()
)
"""

# Per-date weather, summarized over the venue's EVENING window (the only hours a
# night venue cares about — a rainy afternoon that clears by 8pm is irrelevant).
# STAGE 1 SCOPE: this is a descriptive ANNOTATION only — no metric or forecast
# depends on it. See get_weather() and the "Weather → forecast input" note in
# CLAUDE.md for the Stage 2 upgrade path (feed weather into forecasts once cells
# clear MIN_CELL_SAMPLE). is_forecast=1 marks a future/provisional row.
_CREATE_WEATHER_SQLITE = """
CREATE TABLE IF NOT EXISTS event_weather (
    date         TEXT PRIMARY KEY,
    temp_f       REAL,
    precip_mm    REAL,
    condition    TEXT,
    wind_mph     REAL,
    is_forecast  INTEGER DEFAULT 0,
    fetched_at   TEXT DEFAULT (datetime('now'))
)
"""

_CREATE_WEATHER_PG = """
CREATE TABLE IF NOT EXISTS event_weather (
    date         TEXT PRIMARY KEY,
    temp_f       REAL,
    precip_mm    REAL,
    condition    TEXT,
    wind_mph     REAL,
    is_forecast  INTEGER DEFAULT 0,
    fetched_at   TIMESTAMP DEFAULT now()
)
"""

# Simple key/value app settings (e.g. the email address weekly recaps are sent
# to). Kept generic so future preferences don't each need their own column.
_CREATE_SETTINGS_SQLITE = """
CREATE TABLE IF NOT EXISTS app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT,
    updated_at TEXT DEFAULT (datetime('now'))
)
"""

_CREATE_SETTINGS_PG = """
CREATE TABLE IF NOT EXISTS app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT,
    updated_at TIMESTAMP DEFAULT now()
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
        conn.execute(_CREATE_DAILY_REPORTS_SQLITE)
        conn.execute(_CREATE_SCHEDULED_SQLITE)
        conn.execute(_CREATE_DAILY_BRIEF_SQLITE)
        conn.execute(_CREATE_WEATHER_SQLITE)
        conn.execute(_CREATE_SETTINGS_SQLITE)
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
            cur.execute(_CREATE_DAILY_REPORTS_PG)
            cur.execute(_CREATE_SCHEDULED_PG)
            cur.execute(_CREATE_DAILY_BRIEF_PG)
            cur.execute(_CREATE_WEATHER_PG)
            cur.execute(_CREATE_SETTINGS_PG)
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
    payload = json.dumps(metrics)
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
                    (report_date, payload, report_text),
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
                (report_date, payload, report_text),
            )
            conn.commit()
        finally:
            conn.close()


def load_daily_reports(limit: int = 30) -> pd.DataFrame:
    return _query(
        f"SELECT report_date, metrics, report_text, generated_at "
        f"FROM daily_reports ORDER BY report_date DESC LIMIT {limit}"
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
    return _query(
        f"SELECT event_id, date, event_name, event_type, day_of_week, "
        f"attendance, peak_occupancy, bar_sales, food_sales "
        f"FROM events WHERE date >= '{start_date}' AND date <= '{end_date}' "
        f"ORDER BY date"
    )


# ---------------------------------------------------------------------------
# Scheduled (future) events
# ---------------------------------------------------------------------------

def insert_scheduled_event(data: dict) -> None:
    """
    Upsert a planned event. Keyed on (date, event_type); re-inserting the same
    slot refreshes its projections. Never touches the actuals `events` table.
    """
    row = (
        data["date"],
        data["event_name"],
        data["event_type"],
        data["day_of_week"],
        float(data.get("projected_revenue", 0) or 0),
        int(data.get("projected_attendance", 0) or 0),
        float(data.get("projected_avg_spend", 0) or 0),
        data.get("source", "manual"),
    )
    cols = ("date, event_name, event_type, day_of_week, projected_revenue, "
            "projected_attendance, projected_avg_spend, source")
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO scheduled_events ({cols}) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (date, event_type) DO UPDATE SET "
                    "event_name = EXCLUDED.event_name, "
                    "day_of_week = EXCLUDED.day_of_week, "
                    "projected_revenue = EXCLUDED.projected_revenue, "
                    "projected_attendance = EXCLUDED.projected_attendance, "
                    "projected_avg_spend = EXCLUDED.projected_avg_spend, "
                    "source = EXCLUDED.source",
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
                f"INSERT OR REPLACE INTO scheduled_events "
                f"(id, {cols}) VALUES ("
                "(SELECT id FROM scheduled_events WHERE date = ? AND event_type = ?), "
                "?,?,?,?,?,?,?,?)",
                (data["date"], data["event_type"], *row),
            )
            conn.commit()
        finally:
            conn.close()


def load_scheduled_events_in_range(start_date: str, end_date: str) -> pd.DataFrame:
    return _query(
        f"SELECT date, event_name, event_type, day_of_week, projected_revenue, "
        f"projected_attendance, projected_avg_spend, source "
        f"FROM scheduled_events "
        f"WHERE date >= '{start_date}' AND date <= '{end_date}' "
        f"ORDER BY date"
    )


# ---------------------------------------------------------------------------
# Daily AI brief (once per venue-day, 3am-Eastern rollover)
# ---------------------------------------------------------------------------

def load_daily_brief(venue_date: str) -> dict | None:
    """Return the stored brief dict for a venue date, or None if not generated."""
    import json as _json
    df = _query(
        f"SELECT venue_date, brief_json, generated_at FROM daily_brief "
        f"WHERE venue_date = '{venue_date}'"
    )
    if df.empty:
        return None
    row = df.iloc[0]
    brief = row["brief_json"]
    if isinstance(brief, str):
        brief = _json.loads(brief)
    return brief


def save_daily_brief(venue_date: str, brief: dict) -> None:
    import json as _json
    payload = _json.dumps(brief)
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO daily_brief (venue_date, brief_json) "
                    "VALUES (%s, %s) "
                    "ON CONFLICT (venue_date) DO UPDATE "
                    "SET brief_json = EXCLUDED.brief_json, generated_at = now()",
                    (venue_date, payload),
                )
            conn.commit()
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO daily_brief (venue_date, brief_json) "
                "VALUES (?, ?)",
                (venue_date, payload),
            )
            conn.commit()
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# Weather (Open-Meteo) — evening-window summary, cached per date
# ---------------------------------------------------------------------------
# STAGE 1: descriptive annotation on past/recent event nights only. Best-effort
# by design — every failure path returns None so the dashboard renders fine with
# weather missing (same discipline as the PF sentinel). No API key required.
#
# STAGE 2 (future build — NOT wired up): once event volume clears MIN_CELL_SAMPLE
# per (type, day, weather-bucket), feed temp/precip into compute_forecasts() /
# forecast_slot() as a model input. Until then weather must NOT drive any metric
# or projection — small samples make weather/season/holiday hopelessly confounded.
# See CLAUDE.md → "Weather → forecast input (Stage 2)".

# Fixed venue location: Downtown Durham, NC.
VENUE_LAT = 35.9940
VENUE_LON = -78.8986

# The hours that actually matter to a night venue (local time). Weather is
# averaged across this window, not over the whole calendar day.
_WEATHER_EVENING_HOURS = {18, 19, 20, 21, 22, 23, 0, 1}

# Forecast rows go stale (the forecast keeps changing); historical rows are
# immutable once observed. Re-fetch a forecast row older than this many hours.
_WEATHER_FORECAST_TTL_HOURS = 6
_WEATHER_TIMEOUT_SECONDS = 3  # never let a slow API hang the dashboard

# Minimal WMO weather-code → plain-English map (representative buckets).
_WMO_CONDITIONS = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Rain showers", 81: "Rain showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Snow showers",
    95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm",
}


def _weather_from_cache(date_str: str) -> dict | None:
    """Return a cached weather row as a dict, or None if absent."""
    df = _query(
        f"SELECT date, temp_f, precip_mm, condition, wind_mph, is_forecast, "
        f"fetched_at FROM event_weather WHERE date = '{date_str}'"
    )
    if df.empty:
        return None
    return df.iloc[0].to_dict()


def _cache_is_fresh(row: dict) -> bool:
    """Historical rows never expire; forecast rows expire after the TTL."""
    if not int(row.get("is_forecast", 0) or 0):
        return True
    try:
        fetched = pd.to_datetime(row["fetched_at"])
        age_hours = (pd.Timestamp.now() - fetched).total_seconds() / 3600
        return age_hours < _WEATHER_FORECAST_TTL_HOURS
    except Exception:
        return False


def _save_weather(row: dict) -> None:
    cols = ("date, temp_f, precip_mm, condition, wind_mph, is_forecast")
    vals = (row["date"], row["temp_f"], row["precip_mm"],
            row["condition"], row["wind_mph"], int(row["is_forecast"]))
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO event_weather ({cols}) "
                    "VALUES (%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (date) DO UPDATE SET "
                    "temp_f = EXCLUDED.temp_f, precip_mm = EXCLUDED.precip_mm, "
                    "condition = EXCLUDED.condition, wind_mph = EXCLUDED.wind_mph, "
                    "is_forecast = EXCLUDED.is_forecast, fetched_at = now()",
                    vals,
                )
            conn.commit()
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                f"INSERT OR REPLACE INTO event_weather "
                f"({cols}, fetched_at) VALUES (?,?,?,?,?,?,datetime('now'))",
                vals,
            )
            conn.commit()
        finally:
            conn.close()


def _fetch_weather(date_str: str, is_forecast: bool) -> dict | None:
    """
    Pull hourly weather for one date from Open-Meteo and collapse it to the
    evening-window summary. Returns None on any network/parse failure — callers
    treat weather as optional. No API key needed.
    """
    import json as _json
    import urllib.request
    from urllib.parse import urlencode

    # The forecast endpoint serves recent past + future; the archive endpoint
    # serves finalized history. Pick by recency of the requested date.
    base = ("https://api.open-meteo.com/v1/forecast" if is_forecast
            else "https://archive-api.open-meteo.com/v1/archive")
    params = {
        "latitude": VENUE_LAT,
        "longitude": VENUE_LON,
        "start_date": date_str,
        "end_date": date_str,
        "hourly": "temperature_2m,precipitation,weather_code,wind_speed_10m",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "timezone": "America/New_York",  # align with the venue-day clock
    }
    url = f"{base}?{urlencode(params)}"
    # Use certifi's CA bundle explicitly. Some Python installs (notably python.org
    # macOS builds) ship without root certs, which would otherwise fail every
    # HTTPS call with CERTIFICATE_VERIFY_FAILED. certifi rides in via httpx.
    try:
        import ssl
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ctx = None
    try:
        with urllib.request.urlopen(url, timeout=_WEATHER_TIMEOUT_SECONDS, context=ctx) as resp:
            data = _json.loads(resp.read().decode("utf-8"))
        hourly = data["hourly"]
        times = hourly["time"]
        temps = hourly["temperature_2m"]
        precip = hourly["precipitation"]
        codes = hourly["weather_code"]
        winds = hourly["wind_speed_10m"]
    except Exception:
        return None

    # Keep only the evening hours and drop any None readings.
    rows = []
    for i, t in enumerate(times):
        hour = int(t[11:13])  # "YYYY-MM-DDTHH:MM"
        if hour in _WEATHER_EVENING_HOURS and temps[i] is not None:
            rows.append((temps[i], precip[i] or 0.0, codes[i], winds[i] or 0.0))
    if not rows:
        return None

    avg_temp = round(sum(r[0] for r in rows) / len(rows), 1)
    total_precip = round(sum(r[1] for r in rows), 2)
    avg_wind = round(sum(r[3] for r in rows) / len(rows), 1)
    # Headline condition = the code from the wettest evening hour (the night's
    # most notable weather), falling back to the most common code if it's dry.
    wettest = max(rows, key=lambda r: r[1])
    code = wettest[2] if wettest[1] > 0 else max(
        (r[2] for r in rows), key=[r[2] for r in rows].count
    )
    condition = _WMO_CONDITIONS.get(int(code), "Unknown")

    return {
        "date": date_str,
        "temp_f": avg_temp,
        "precip_mm": total_precip,
        "condition": condition,
        "wind_mph": avg_wind,
        "is_forecast": 1 if is_forecast else 0,
    }


def get_weather(date_str: str) -> dict | None:
    """
    Evening-window weather summary for a single date (YYYY-MM-DD), cached in
    event_weather. Returns a dict with temp_f / precip_mm / condition / wind_mph
    / is_forecast, or None if unavailable (network down, future beyond forecast
    horizon, no data). Lazy: fetches once per date, then serves from cache.
    """
    cached = _weather_from_cache(date_str)
    if cached and _cache_is_fresh(cached):
        return cached

    try:
        target = pd.to_datetime(date_str).date()
        today = pd.Timestamp.now().date()
    except Exception:
        return cached  # malformed date — return stale cache if we have it

    # Forecast endpoint covers recent past + the next ~16 days; older dates use
    # the archive. is_forecast flags genuinely-future nights (provisional data).
    is_forecast = target > today
    use_forecast_endpoint = target >= today - timedelta(days=5)

    fresh = _fetch_weather(date_str, use_forecast_endpoint)
    fresh = fresh or _fetch_weather(date_str, not use_forecast_endpoint)  # retry other endpoint
    if not fresh:
        return cached  # keep any stale row rather than nothing
    fresh["is_forecast"] = 1 if is_forecast else 0
    _save_weather(fresh)
    return fresh


# ---------------------------------------------------------------------------
# App settings (key/value) — e.g. report_email for weekly recaps
# ---------------------------------------------------------------------------

def get_setting(key: str, default: str | None = None) -> str | None:
    """Return a stored setting value, or `default` if unset."""
    df = _query(f"SELECT value FROM app_settings WHERE key = '{key}'")
    if df.empty or df.iloc[0]["value"] is None:
        return default
    return str(df.iloc[0]["value"])


def set_setting(key: str, value: str) -> None:
    """Upsert a setting value."""
    if _use_postgres():
        _init_pg()
        conn = _pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO app_settings (key, value) VALUES (%s, %s) "
                    "ON CONFLICT (key) DO UPDATE "
                    "SET value = EXCLUDED.value, updated_at = now()",
                    (key, value),
                )
            conn.commit()
        finally:
            conn.close()
    else:
        _init_sqlite()
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO app_settings (key, value, updated_at) "
                "VALUES (?, ?, datetime('now'))",
                (key, value),
            )
            conn.commit()
        finally:
            conn.close()
