# Venue Intelligence

An analytics dashboard for a small bar or event venue (about 100 guests). The
owner logs each night's event; the app works out which events drive revenue
and attendance and explains the results in plain English.

Small venues rarely get this kind of reporting, because enterprise tools are
priced and built for much larger operators.

<!-- TODO: add a dashboard screenshot at docs/screenshot.png, then uncomment:
![Venue Intelligence dashboard](docs/screenshot.png)
-->

**Status:** working prototype. It was completed but has not been adopted by a
venue. All data in this repository is synthetic sample data, and "Urban Rose"
is a placeholder venue name used in the interface.

---

## What it does

| Area | What you get |
|------|--------------|
| **Overview** | Revenue, attendance, spend per guest and occupancy for each event, with 30-day trends and a day-of-week by event-type comparison. |
| **Schedule** | Suggested events for upcoming open weeks, with projected revenue, shown next to what actually happened. |
| **Log Event** | A short form for recording an event's sales and attendance. Insights update straight away. |
| **Marketing** | Draft social media copy for upcoming events, based on what has performed well. |
| **Daily report** | A scheduled job writes a short morning summary of the previous day. |
| **Toast POS sync** | A scheduled job can pull the previous day's sales from a Toast point-of-sale account. Built against the Toast API but not connected to a live account. |

---

## Design choices

**Code calculates every number; the AI only explains.** All metrics (sales
totals, spend per guest, occupancy, trends, return on promo spend) are
computed in pandas. The Claude API is used only to turn those numbers into
recommendations and copy. If no API key is set, the app falls back to
rule-based recommendations, so it still runs end to end.

**One file talks to the database.** Every read and write goes through
`database/db.py`. Agents and the dashboard never query the database directly,
so changing the data source means changing one file.

**AI cost is kept low.** Schedule suggestions are cached per week, routine
summaries use a small model, and the larger model is used only for scheduling
and marketing copy.

**Small samples are flagged.** A day and event-type combination seen fewer
than twice is shown as directional only, so one good night cannot drive a
recommendation.

---

## How it fits together

```
Streamlit dashboard (app/)
        |
        v
Agents (agents/)  -->  Claude API (wording only)
        |
        v
Data layer (database/db.py)
        |
        +--> SQLite (local, created and seeded automatically)
        +--> Postgres on Supabase (when DATABASE_URL is set)

GitHub Actions (.github/workflows/)
        +--> Toast sales sync, daily
        +--> Daily report, daily
```

```
venue-intelligence/
├── app/                  # Streamlit dashboard: tabs, components, theme
│   └── dashboard.py      # Entry point
├── agents/
│   ├── event_intelligence_agent.py   # Metrics, trends, recommendations
│   ├── booking_optimizer_agent.py    # Schedule suggestions
│   ├── marketing_agent.py            # Social copy
│   ├── daily_report_agent.py         # Morning summary
│   └── customer_flow_agent.py        # Placeholder, not built
├── database/db.py        # The only file that touches the database
├── integrations/         # Toast POS client and sync job
├── reports/              # Markdown report writer
├── data/                 # Synthetic sample data and seed script
├── tests/                # Tests for the metric calculations
└── .github/workflows/    # Scheduled jobs
```

---

## Run it locally

You need Python 3.10 or later. No accounts or keys are required: without them
the app uses a local SQLite database, seeded from the sample data, and
rule-based recommendations.

```bash
git clone https://github.com/council7/venue-intelligence.git
cd venue-intelligence

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
streamlit run app/dashboard.py
```

The dashboard opens at `http://localhost:8501`.

To run the analysis without the dashboard:

```bash
python -m agents.event_intelligence_agent
```

### Optional settings

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill
in what you need. That file is ignored by git and should never be committed.

| Setting | What it turns on |
|---------|------------------|
| `anthropic_api_key` | AI-written recommendations, schedule suggestions and marketing copy |
| `database_url` | Postgres (Supabase) instead of local SQLite |
| `app_password` | A password screen in front of the dashboard |
| `toast_client_id`, `toast_client_secret`, `toast_restaurant_guid` | Toast POS sales sync |

### Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests cover the metric calculations and confirm that recommendations still
work with no API key.

---

## What is not built

- **Customer flow.** Occupancy from cameras or a door counter is a placeholder
  only (`agents/customer_flow_agent.py`).
- **Live point-of-sale data.** The Toast sync has not been run against a real
  account.
- **Real venue data.** Everything here is synthetic.

---

## How this was built

I designed and directed this project: the problem, the metrics, the
architecture rule and the guardrails above are my decisions, and I reviewed and
tested the results. Most of the code was written with AI coding agents (Claude
Code and Cursor), which is visible in the commit history. `CLAUDE.md`,
`.mcp.json` and `skills-lock.json` are configuration files for those tools.

Christian-Mical Council

---

## License

Copyright (c) 2026 Christian-Mical Council. All rights reserved.

This code is published for viewing and evaluation only. It is not open source.
You may not copy, modify, distribute or use it, in whole or in part, without
written permission. See `LICENSE`.
