# Venue Intelligence — Claude Code Guide

## What This Project Is

An AI-powered analytics dashboard for a small bar/lounge (~100-person capacity).
The owner logs events after each night. The system analyzes sales, attendance, and
occupancy data to surface insights and recommendations.

Built with Python + Streamlit. No live cameras, POS systems, or social APIs are
connected yet — all data comes from a local SQLite database.

---

## Current Build Status

### Done
- **Event Intelligence Agent** (`agents/event_intelligence_agent.py`) — fully working.
  Reads event/sales/traffic data, computes metrics, generates plain-English
  recommendations, writes a Markdown report to `reports/`.
- **SQLite database** (`data/venue.db`) — auto-created and seeded from sample CSVs
  on first launch. Persists all event data across sessions.
- **Log Event form** (`app/dashboard.py`) — Streamlit form for logging a new event
  (name, type, date, sales, attendance). Saves to SQLite, clears analytics cache,
  updates insights immediately.
- **Streamlit dashboard** (`app/dashboard.py`) — 4 tabs: Event Intelligence (live),
  Log Event (live), Customer Flow (placeholder), Marketing (placeholder).
- **Google Sheets integration** (`database/db.py`) — code is written but NOT
  configured. Activates when `SPREADSHEET_ID` env var is set. On hold for now.

### Not Started Yet (build in this order)
1. **Marketing Agent with Claude API** — takes Event agent's insights, calls
   Claude to generate Instagram/social copy for upcoming events. Stub is at
   `agents/marketing_agent.py`.
2. **Deploy to Streamlit Cloud** — push to GitHub, connect at share.streamlit.io,
   paste secrets. Owner gets a permanent URL.
3. **Customer Flow Agent** — future; needs camera or manual headcount feed.

---

## Tech Stack

- **Language:** Python 3.10+
- **Dashboard:** Streamlit
- **Database:** SQLite via `database/db.py` (the data-access seam — swap here for new sources)
- **Data:** pandas DataFrames throughout
- **AI (planned):** Anthropic Claude API for Marketing Agent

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
