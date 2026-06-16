"""
agents/daily_report_agent.py
-----------------------------
Autonomous daily business report agent.

Single source of truth: the recap shown at the top of the Event Intelligence
tab and this saved daily report are computed from the SAME place —
EventIntelligenceAgent.compute_recap() — so the two never disagree. This agent
adds persistence (writes to the daily_reports table for history) and a written
recommendation on top of that shared recap.

Values whose data source isn't connected yet (peak occupancy TIME → Customer
Flow feed; transactions / conversion → POS) are reported as Planned Features
(PF) rather than fabricated. Works with or without an ANTHROPIC_API_KEY.

USAGE (manual):
    python -m agents.daily_report_agent

SCHEDULED:
    GitHub Action runs this each morning:
        python -m agents.daily_report_agent
"""

import os
import sys
from datetime import date
from pathlib import Path

import anthropic

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common import PF, pf_text, PF_LEGEND
from database.db import save_daily_report
from agents.event_intelligence_agent import EventIntelligenceAgent


class DailyReportAgent:

    def __init__(self, report_date: date | None = None):
        # report_date is retained for API compatibility; the report is anchored
        # to the most recent event night returned by the shared recap.
        self.report_date = report_date
        self._api_key = os.environ.get("ANTHROPIC_API_KEY")
        self.client = anthropic.Anthropic(api_key=self._api_key) if self._api_key else None

    # ------------------------------------------------------------------ #
    # Step 1: Gather the most recent night via the shared recap
    # ------------------------------------------------------------------ #
    def collect_metrics(self) -> dict | None:
        ctx = EventIntelligenceAgent().run(write_report=False, generate_ai=False)
        recap = ctx.get("recap")
        if not recap:
            return None
        return {
            "date":                recap["date"],
            "day_of_week":         recap["day_of_week"],
            "event_name":          recap["event_name"],
            "event_type":          recap["event_type"],
            "total_visitors":      recap["attendance"],
            "total_revenue":       round(float(recap["total_sales"]), 2),
            "avg_spend_per_guest": recap["avg_spend_per_guest"],
            "occupancy_pct":       recap["occupancy_pct"],
            "trend_vs_type_pct":   recap.get("trend_vs_type_pct"),
            "forecast_error_pct":  recap.get("forecast_error_pct"),
            # Planned Features — awaiting their data sources.
            "peak_occupancy_time": PF,   # Customer Flow feed
            "transactions":        PF,   # POS
            "conversion_rate":     PF,   # POS
            "longest_queue":       PF,   # Customer Flow feed
        }

    # ------------------------------------------------------------------ #
    # Step 2: Recommendation (Claude when available, rule-based otherwise)
    # ------------------------------------------------------------------ #
    def generate_recommendation(self, metrics: dict) -> str:
        if self.client is None:
            return self._rule_based_recommendation(metrics)

        trend = (
            f"{metrics['trend_vs_type_pct']:+.1f}% vs the typical {metrics['event_type']} night"
            if metrics.get("trend_vs_type_pct") is not None else "no comparable history"
        )
        prompt = f"""You are a business advisor for a small bar/lounge (~100 person capacity).
Here are the most recent event night's ({metrics['date']}, {metrics['day_of_week']}) metrics:

- Event: {metrics['event_name']} ({metrics['event_type']})
- Visitors: {metrics['total_visitors']}
- Revenue: ${metrics['total_revenue']:,.2f}
- Avg spend/guest: ${metrics['avg_spend_per_guest']:.2f}
- Occupancy: {metrics['occupancy_pct']:.0f}%
- Performance: {trend}

Write ONE specific, actionable recommendation the owner can act on this week.
Be direct and concrete. Maximum 2 sentences."""

        message = self.client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=150,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text.strip()

    @staticmethod
    def _rule_based_recommendation(metrics: dict) -> str:
        tvt = metrics.get("trend_vs_type_pct")
        if tvt is not None and tvt >= 10:
            return (
                f"{metrics['event_name']} beat the typical {metrics['event_type']} "
                f"night by {tvt:.0f}% — repeat its promotion and consider a follow-up date."
            )
        if tvt is not None and tvt <= -10:
            return (
                f"{metrics['event_name']} came in {abs(tvt):.0f}% under the typical "
                f"{metrics['event_type']} night — review timing, lineup, and promotion before rebooking."
            )
        return (
            f"{metrics['event_name']} drew {metrics['total_visitors']} guests at "
            f"${metrics['avg_spend_per_guest']:.2f}/head; test a small upsell to lift spend per guest."
        )

    # ------------------------------------------------------------------ #
    # Step 3: Format and save the report
    # ------------------------------------------------------------------ #
    def format_report(self, metrics: dict, recommendation: str) -> str:
        trend = (
            f"{metrics['trend_vs_type_pct']:+.1f}% vs typical {metrics['event_type']} night"
            if metrics.get("trend_vs_type_pct") is not None else "—"
        )
        forecast = (
            f"{metrics['forecast_error_pct']:+.1f}% vs forecast"
            if metrics.get("forecast_error_pct") is not None else "—"
        )
        lines = [
            f"# Daily Report — {metrics['date']} ({metrics['day_of_week']})",
            "",
            "## Night Summary",
            "",
            f"**Event:** {metrics['event_name']} ({metrics['event_type']})",
            f"**Visitors:** {metrics['total_visitors']}",
            f"**Revenue:** ${metrics['total_revenue']:,.2f}",
            f"**Avg spend / guest:** ${metrics['avg_spend_per_guest']:.2f}",
            f"**Occupancy:** {metrics['occupancy_pct']:.0f}%",
            f"**Performance:** {trend} · {forecast}",
            "",
            f"**Peak occupancy time:** {pf_text(metrics['peak_occupancy_time'])}",
            f"**Transactions:** {pf_text(metrics['transactions'])}",
            f"**Conversion rate:** {pf_text(metrics['conversion_rate'])}",
            f"**Longest queue:** {pf_text(metrics['longest_queue'])}",
            "",
            f"_{PF_LEGEND}._",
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
        if metrics is None:
            return {
                "metrics": None,
                "report_text": "No events on record yet. Log an event to generate a report.",
            }
        recommendation = self.generate_recommendation(metrics)
        report_text = self.format_report(metrics, recommendation)
        save_daily_report(metrics["date"], metrics, report_text)
        return {"metrics": metrics, "report_text": report_text}


if __name__ == "__main__":
    agent = DailyReportAgent()
    result = agent.run()
    print(result["report_text"])
