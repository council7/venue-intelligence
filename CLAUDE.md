# Venue Intelligence — Claude Code Guide

## What This Project Is

An AI-powered analytics dashboard for a small bar/lounge (~100-person capacity).
The owner logs events after each night. The system analyzes sales, attendance, and
occupancy data to surface insights and recommendations.

Built with Python + Streamlit. Deployed on Streamlit Cloud with Supabase (Postgres)
as the production database. Local dev uses SQLite.

---

## Current Build Status

### Done
- **Event Intelligence Agent** (`agents/event_intelligence_agent.py`) — fully working.
  Reads event/sales/traffic data, computes metrics, generates plain-English
  recommendations, writes a Markdown report to `reports/`.
- **SQLite database** (`data/venue.db`) — auto-created and seeded from sample CSVs
  on first launch. Used for local dev only.
- **Supabase / Postgres** (`database/db.py`) — production database on Streamlit Cloud.
  Activates when `DATABASE_URL` env var is set. Auto-creates table and seeds on first run.
- **Log Event form** (`app/dashboard.py`) — Streamlit form for logging a new event
  (name, type, date, sales, attendance). Saves to DB, clears analytics cache,
  updates insights immediately.
- **Streamlit dashboard** (`app/dashboard.py`) — 4 tabs: Event Intelligence (live),
  Log Event (live), Customer Flow (placeholder), Marketing (live).
- **Marketing Agent** (`agents/marketing_agent.py`) — uses Claude API to generate
  Instagram/social copy from Event Intelligence insights.
- **Deployed to Streamlit Cloud** — live at share.streamlit.io.
- **Weather annotation (Stage 1)** — `database/db.py:get_weather(date)` pulls an
  evening-window (6pm–1am) summary from Open-Meteo (no API key), caches it in the
  `event_weather` table, and the Event Intelligence recap shows it as a
  descriptive label on the most recent event night. Best-effort: every failure
  path returns `None` and the UI renders fine without it. **Nothing depends on
  weather as a metric** — it does not feed any forecast yet (by design).

### Not Started Yet
1. **Customer Flow Agent** — future; needs camera or manual headcount feed.
2. **Weather → forecast input (Stage 2)** — promote weather from a display
   annotation to a forecast feature. **Gating condition:** only once each
   `(event_type, day_of_week, weather-bucket)` cell clears `MIN_CELL_SAMPLE`
   (see `agents/event_intelligence_agent.py`). Below that floor, weather is
   hopelessly confounded with season/holidays/paydays on this small dataset, so
   feeding it in would manufacture spurious "rainy nights earn more" signals off
   2–3 events. When the gate is met: backfill historical weather for past events,
   add a coarse weather bucket (e.g. clear / rain / cold) as a dimension in
   `compute_forecasts()` / `forecast_slot()`, and respect the same
   tier-fallback + `low_confidence` discipline already used for type/day cells.
   Forecast-horizon caveat: weather forecasts are only reliable ~7 days out, so
   far-future scheduled events must fall back to the weather-agnostic projection.

---

## Tech Stack

- **Language:** Python 3.10+
- **Dashboard:** Streamlit
- **Database:** Supabase/Postgres (prod) or SQLite (local) via `database/db.py`
- **Data:** pandas DataFrames throughout
- **AI:** Anthropic Claude API (Marketing Agent)

---

## How to Run

```bash
cd /Users/christian/Documents/Projects/venue-intelligence
source .venv/bin/activate
streamlit run app/dashboard.py
```

Or run the agent alone (no UI):
```bash
python -m agents.event_intelligence_agent
```

---

## Architecture Rule

All data reads and writes go through `database/db.py`. Agents and the dashboard
never touch the database directly. This keeps future integrations (POS, Google
Sheets, camera pipelines) isolated to one file.

---

## Folder Structure

```
venue-intelligence/
├── app/dashboard.py                  # Streamlit UI (entry point)
├── agents/
│   ├── event_intelligence_agent.py   # IMPLEMENTED
│   ├── marketing_agent.py            # STUB — build next
│   └── customer_flow_agent.py        # STUB — future
├── data/
│   ├── venue.db                      # Live SQLite database
│   └── sample_*.csv                  # Seed data only (already loaded into DB)
├── database/db.py                    # Data-access layer
├── reports/report_generator.py       # Markdown report writer
└── .streamlit/secrets.toml.example   # Template for Google Sheets credentials
```
