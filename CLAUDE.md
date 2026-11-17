# Venue Intelligence — Claude Code Guide

## What This Project Is

An AI-powered analytics dashboard for a small bar/lounge (~100-person capacity).
The owner logs events after each night. The system analyzes sales, attendance, and
occupancy data to surface insights and recommendations.

Built with Python + Streamlit. Deployed on Streamlit Cloud with Supabase (Postgres)
as the production database. Local dev uses SQLite.

This is a portfolio prototype. All data is synthetic, and "Urban Rose" is a
placeholder venue name used in the UI.

---

## Current Build Status

### Done
- **Event Intelligence Agent** (`agents/event_intelligence_agent.py`) — computes
  per-event metrics, 30-day trends, forecasts, promo ROI and a day-of-week ×
  event-type matrix; generates recommendations (Claude Haiku, with a rule-based
  fallback when no API key is set); writes a Markdown report to `reports/`.
- **Booking Optimizer Agent** (`agents/booking_optimizer_agent.py`) — suggests
  events for upcoming open weeks (Claude Opus), caches each week's schedule in
  the database, and matches suggestions against actual results.
- **Marketing Agent** (`agents/marketing_agent.py`) — uses the Claude API (Opus)
  to draft Instagram/social copy from Event Intelligence insights.
- **Daily Report Agent** (`agents/daily_report_agent.py`) — summarizes the
  previous day and saves it to the `daily_reports` table. Run by the
  `daily_report.yml` GitHub Action at 08:00 UTC.
- **Toast POS integration** (`integrations/`) — client, nightly sync job
  (`toast_sync.yml`, 07:00 UTC) and a Connect Toast section in Settings with
  test, dry-run and sync controls. Not yet run against a live Toast account.
- **Database layer** (`database/db.py`) — SQLite locally (`data/venue.db`,
  auto-created and seeded from the sample CSVs, gitignored); Postgres/Supabase
  when `DATABASE_URL` is set. Auto-creates tables and seeds on first run.
- **Streamlit dashboard** (`app/dashboard.py`) — 5 pages: Overview, Schedule,
  Log Event, Marketing, Settings (Toast POS, Daily Report, Customer Flow).
- **Password gate** (`app/utils/auth.py`) — shared password, active only when
  `app_password` is set in Streamlit secrets.
- **Tests** (`tests/test_event_metrics.py`) — cover the metric calculations and
  the rule-based fallback.
- **Deployed to Streamlit Cloud.**

### Not Started Yet
1. **Customer Flow Agent** (`agents/customer_flow_agent.py`) — placeholder that
   returns a message; needs a camera or manual headcount feed. It is imported
   by `app/tabs/settings.py`, so do not delete it without updating that tab.

---

## Tech Stack

- **Language:** Python 3.10+
- **Dashboard:** Streamlit, Plotly
- **Database:** Supabase/Postgres (prod) or SQLite (local) via `database/db.py`
- **Data:** pandas DataFrames throughout
- **AI:** Anthropic Claude API — Haiku for recommendations and daily reports,
  Opus for booking suggestions and marketing copy
- **Scheduling:** GitHub Actions

---

## How to Run

From the repository root:

```bash
source .venv/bin/activate
streamlit run app/dashboard.py
```

Or run the agent alone (no UI):
```bash
python -m agents.event_intelligence_agent
```

Run the tests:
```bash
pip install -r requirements-dev.txt
pytest
```

---

## Rules

- **Architecture:** all data reads and writes go through `database/db.py`.
  Agents and the dashboard never touch the database directly. This keeps
  integrations (POS, Google Sheets, camera pipelines) isolated to one file.
- **Numbers come from code, not the model:** every metric is calculated in
  pandas. Claude is only asked to explain or word results that code has already
  computed. Keep the rule-based fallback working when no API key is present.
- **Secrets:** never commit `.streamlit/secrets.toml` or `.env`. Keys are read
  from Streamlit secrets or environment variables (GitHub Actions secrets in
  the workflows).
- **Keep the docs current:** when a feature is added or changes status, update
  this file and `README.md` in the same change.

---

## Folder Structure

```
venue-intelligence/
├── app/
│   ├── dashboard.py                  # Streamlit UI (entry point)
│   ├── tabs/                         # overview, schedule, log_event, marketing, settings
│   ├── components/                   # KPI row, charts, cards, navigation
│   ├── styles/theme.py               # CSS theme
│   └── utils/                        # auth, caching, date filter, secrets
├── agents/
│   ├── event_intelligence_agent.py   # IMPLEMENTED
│   ├── booking_optimizer_agent.py    # IMPLEMENTED
│   ├── marketing_agent.py            # IMPLEMENTED
│   ├── daily_report_agent.py         # IMPLEMENTED
│   └── customer_flow_agent.py        # PLACEHOLDER — future
├── integrations/                     # Toast POS client, sync job, status helpers
├── data/
│   ├── sample_*.csv                  # Synthetic seed data
│   ├── test_phase_seed.py            # Generates rolling test data
│   └── venue.db                      # Local SQLite database (gitignored)
├── database/db.py                    # Data-access layer
├── reports/report_generator.py       # Markdown report writer
├── tests/                            # pytest tests for metric calculations
├── .github/workflows/                # daily_report.yml, toast_sync.yml
└── .streamlit/secrets.toml.example   # Template for all secrets
```
