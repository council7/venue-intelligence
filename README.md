# AI Venue Intelligence (MVP)

A modular analytics system for a small bar/lounge (~100-person capacity). It
turns event, sales, and foot-traffic data into clear metrics and plain-English
recommendations for the owner — viewed through a Streamlit dashboard.

> **This version uses sample CSV data only.** No live cameras, POS systems, or
> social media APIs are connected. The code is structured so those can be
> plugged in later without rewrites.

---

## What's included

| Component | Status | Description |
|-----------|--------|-------------|
| **Event Intelligence Agent** | ✅ Implemented | Reads events/sales/traffic, computes metrics, writes recommendations + a report. |
| **Customer Flow Agent** | 🔜 Placeholder | Will analyze camera/video data (occupancy, dwell time, queues). |
| **Marketing Agent** | 🔜 Placeholder | Will generate event promotions and posting copy. |
| **Dashboard** | ✅ Implemented | Streamlit UI showing the Event agent's output; tabs reserved for the others. |

---

## Project structure

```
venue-intelligence/
├── app/
│   └── dashboard.py                 # Streamlit dashboard (entry point)
├── agents/
│   ├── event_intelligence_agent.py  # Implemented this version
│   ├── customer_flow_agent.py       # Placeholder
│   └── marketing_agent.py           # Placeholder
├── data/
│   ├── sample_events.csv            # One row per event
│   ├── sample_sales.csv             # Bar + food sales per event
│   └── sample_traffic.csv           # Hourly entries + occupancy per event
├── database/
│   └── db.py                        # Data-access layer (the swap-in seam)
├── reports/
│   └── report_generator.py          # Writes the Markdown report
├── requirements.txt
└── README.md
```

### How the data connects
All three CSVs share `event_id` and `date`. The Event agent collapses the
hourly traffic into per-event totals (attendance = sum of entries, peak
occupancy = max occupancy), then merges everything into one table.

---

## Running it locally

You need **Python 3.10+**.

**1. Open a terminal in this folder**
```bash
cd venue-intelligence
```

**2. (Recommended) Create and activate a virtual environment**
```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS/Linux
# .venv\Scripts\activate         # Windows (PowerShell)
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4a. Run the dashboard (main way to use the app)**
```bash
streamlit run app/dashboard.py
```
This opens a browser tab at `http://localhost:8501` with the dashboard. It also
writes a fresh report to `reports/event_intelligence_report.md`.

**4b. Or run just the agent from the command line (quick check, no UI)**
```bash
python -m agents.event_intelligence_agent
```
This prints the metrics table and recommendations, and saves the same report.

---

## Extending it later

The design keeps future integrations low-friction:

- **Real data source:** replace the CSV loaders in `database/db.py` with
  database queries or POS/API calls. Nothing else needs to change.
- **Live cameras:** implement `CustomerFlowAgent` against a video/headcount
  feed; return a metrics dict shaped like the Event agent's.
- **AI marketing copy:** implement `MarketingAgent.generate_promotions()` to
  pass the Event agent's summary into the Claude API and draft promotions.
- **More insights:** the recommendation logic in `event_intelligence_agent.py`
  is plain rule-based code today — a natural place to add an LLM later.
