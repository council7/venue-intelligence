"""
agents/daily_report_agent.py
-----------------------------
Autonomous daily business report agent.

Runs each morning to summarize the previous day:
  - Pulls event, sales, and headcount data for yesterday
  - Computes key metrics (visitors, revenue, peak occupancy, queue)
  - Calls Claude to write a plain-English recommendation
  - Saves the report to the daily_reports table in Supabase

USAGE (manual):
    python -m agents.daily_report_agent

SCHEDULED:
    GitHub Action runs this at 8am daily via:
        python -m agents.daily_report_agent
"""

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import anthropic
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.utils.config import get_secret
from database.db import load_events, load_sales, load_headcount, load_day_transactions, save_daily_report


class DailyReportAgent:

    def __init__(self, report_date: date | None = None):
        self.report_date = report_date or date.today() - timedelta(days=1)
        api_key = get_secret("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Add it to environment variables "
                "or Streamlit secrets as anthropic_api_key."
            )
        self.client = anthropic.Anthropic(api_key=api_key)

    # ------------------------------------------------------------------ #
    # Step 1: Gather yesterday's data
    # ------------------------------------------------------------------ #
    def collect_metrics(self) -> dict:
        date_str = str(self.report_date)

        events = load_events()
        sales = load_sales()
        headcount = load_headcount(date_str)

        # Filter to yesterday's events
        day_events = events[events["date"] == date_str]
        day_sales = sales[sales["date"] == date_str]

        # Revenue
        total_revenue = float(
            day_sales[["bar_sales", "food_sales"]].apply(pd.to_numeric, errors="coerce").sum().sum()
        ) if not day_sales.empty else 0.0

        # Visitors (sum of attendance across all events that day)
        total_visitors = int(
            pd.to_numeric(day_events["attendance"] if "attendance" in day_events.columns else pd.Series([0]), errors="coerce").sum()
        ) if not day_events.empty else 0

        # Top event by attendance
        top_event = None
        if not day_events.empty and "attendance" in day_events.columns:
            day_events = day_events.copy()
            day_events["attendance"] = pd.to_numeric(day_events["attendance"], errors="coerce").fillna(0)
            top_row = day_events.loc[day_events["attendance"].idxmax()]
            top_event = top_row.get("event_name", top_row.get("event_type", "Unknown"))

        # Peak occupancy time and longest queue from hourly headcount
        peak_time = None
        longest_queue = None
        longest_queue_time = None

        if not headcount.empty:
            headcount["visitor_count"] = pd.to_numeric(headcount["visitor_count"], errors="coerce").fillna(0)
            headcount["queue_length"] = pd.to_numeric(headcount["queue_length"], errors="coerce").fillna(0)

            peak_row = headcount.loc[headcount["visitor_count"].idxmax()]
            peak_time = str(peak_row["recorded_at"])

            queue_row = headcount.loc[headcount["queue_length"].idxmax()]
            longest_queue = int(queue_row["queue_length"])
            longest_queue_time = str(queue_row["recorded_at"])

        # Transactions and conversion rate from Toast sync (when connected)
        transactions = load_day_transactions(date_str)
        conversion_rate = None
        if transactions is not None and total_visitors > 0:
            conversion_rate = round(transactions / total_visitors, 4)

        return {
            "date": date_str,
            "total_visitors": total_visitors,
            "total_revenue": round(total_revenue, 2),
            "transactions": transactions,
            "conversion_rate": conversion_rate,
            "top_event": top_event,
            "peak_occupancy_time": peak_time,
            "longest_queue_minutes": longest_queue,
            "longest_queue_time": longest_queue_time,
        }

    # ------------------------------------------------------------------ #
    # Step 2: Ask Claude for a recommendation
    # ------------------------------------------------------------------ #
    def generate_recommendation(self, metrics: dict) -> str:
        prompt = f"""You are a business advisor for a small bar/lounge (~100 person capacity).
Here are yesterday's ({metrics['date']}) key metrics:

- Visitors: {metrics['total_visitors']}
- Revenue: ${metrics['total_revenue']:,.2f}
- Transactions: {metrics['transactions'] if metrics['transactions'] is not None else 'N/A (POS not yet connected)'}
- Conversion rate: {metrics['conversion_rate'] if metrics['conversion_rate'] is not None else 'N/A'}
- Top event: {metrics['top_event'] or 'None'}
- Peak occupancy time: {metrics['peak_occupancy_time'] or 'N/A (headcount not yet tracked)'}
- Longest queue: {f"{metrics['longest_queue_minutes']} min at {metrics['longest_queue_time']}" if metrics['longest_queue_minutes'] else 'N/A'}

Write ONE specific, actionable recommendation the owner can act on this week.
Be direct and concrete. Maximum 2 sentences."""

        message = self.client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=150,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text.strip()

    # ------------------------------------------------------------------ #
    # Step 3: Format and save the report
    # ------------------------------------------------------------------ #
    def format_report(self, metrics: dict, recommendation: str) -> str:
        transactions = metrics["transactions"] if metrics["transactions"] is not None else "— (awaiting POS)"
        conversion = f"{metrics['conversion_rate']:.1%}" if metrics["conversion_rate"] is not None else "— (awaiting POS)"
        queue = (
            f"{metrics['longest_queue_minutes']} min at {metrics['longest_queue_time']}"
            if metrics["longest_queue_minutes"]
            else "— (awaiting headcount)"
        )

        lines = [
            f"# Daily Report — {metrics['date']}",
            "",
            "## Yesterday Summary",
            "",
            f"**Visitors:** {metrics['total_visitors']}",
            f"**Revenue:** ${metrics['total_revenue']:,.2f}",
            f"**Transactions:** {transactions}",
            f"**Conversion Rate:** {conversion}",
            "",
            f"**Top Event:** {metrics['top_event'] or '—'}",
            f"**Peak Occupancy:** {metrics['peak_occupancy_time'] or '— (awaiting headcount)'}",
            f"**Longest Queue:** {queue}",
            "",
            "## Recommendation",
            "",
            recommendation,
        ]
        return "\n".join(lines)

    # ------------------------------------------------------------------ #
    # Orchestrator
    # ------------------------------------------------------------------ #
    def run(self) -> dict:
        metrics = self.collect_metrics()
        recommendation = self.generate_recommendation(metrics)
        report_text = self.format_report(metrics, recommendation)
        save_daily_report(str(self.report_date), metrics, report_text)
        return {"metrics": metrics, "report_text": report_text}


if __name__ == "__main__":
    agent = DailyReportAgent()
    result = agent.run()
    print(result["report_text"])
