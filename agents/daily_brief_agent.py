"""
agents/daily_brief_agent.py
---------------------------
The once-per-day AI layer for Event Intelligence.

All the expensive Claude work for the Event Intelligence tab is consolidated
into ONE structured call per venue business-day, persisted in the daily_brief
table and keyed by the 3am-Eastern venue date. On every later load the same day
the stored brief is reused, so:

  - metric computation (EventIntelligenceAgent) stays fast and refreshes the
    instant a new event is logged, while
  - the AI prose (5 recommendations + a last-night recap insight + a next-night
    suggestion) is generated at most once per venue-day and reset at 3am ET.

Without an ANTHROPIC_API_KEY the agent falls back to rule-based text so the
dashboard stays fully functional offline.
"""

import json
import os
import sys
from pathlib import Path

import anthropic

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common import venue_date
from database.db import load_daily_brief, save_daily_brief
from agents.event_intelligence_agent import EventIntelligenceAgent


class DailyBriefAgent:

    def __init__(self) -> None:
        self._api_key = os.environ.get("ANTHROPIC_API_KEY")

    # ------------------------------------------------------------------ #
    # Public entry point
    # ------------------------------------------------------------------ #
    def run(self, context: dict | None = None, force: bool = False) -> dict:
        """
        Return the full Event Intelligence bundle with the AI brief merged in.

        context : the dict from EventIntelligenceAgent.run(generate_ai=False).
                  Computed here if not supplied (so the agent works standalone).
        force   : regenerate today's brief even if one is already cached.
        """
        if context is None:
            context = EventIntelligenceAgent().run(write_report=True, generate_ai=False)

        vdate = str(venue_date())
        cached = None if force else load_daily_brief(vdate)

        if cached is None:
            brief = self._generate(context)
            brief["venue_date"] = vdate
            save_daily_brief(vdate, brief)
            from_cache = False
        else:
            brief = cached
            from_cache = True

        merged = dict(context)
        merged["recommendations"] = brief.get("recommendations", [])
        merged["recap_insight"] = brief.get("recap_insight")
        merged["next_insight"] = brief.get("next_insight")
        merged["brief_venue_date"] = vdate
        merged["brief_from_cache"] = from_cache
        merged["brief_source"] = brief.get("source", "ai")
        return merged

    # ------------------------------------------------------------------ #
    # Brief generation
    # ------------------------------------------------------------------ #
    def _generate(self, context: dict) -> dict:
        if not self._api_key:
            return self._rule_based(context)
        try:
            client = anthropic.Anthropic(api_key=self._api_key)
            prompt = self._build_prompt(context)
            message = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=900,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = message.content[0].text.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            data = json.loads(raw.strip())
            recs = data.get("recommendations", [])
            return {
                "recommendations": recs[:5],
                "recap_insight": data.get("recap_insight"),
                "next_insight": data.get("next_insight"),
                "source": "ai",
            }
        except Exception:
            return self._rule_based(context)

    def _build_prompt(self, context: dict) -> str:
        eia = EventIntelligenceAgent()
        eia.metrics = context["metrics"]

        summary = context["summary"]
        trends = context.get("trends", {})
        matrix = context.get("day_type_matrix")
        recap = context.get("recap")
        nxt = (context.get("next_scheduled") or {}).get("next_night")

        day_signal = eia._format_day_signal(matrix)
        table = context["metrics"].to_markdown(index=False)

        recap_block = "RECAP: no prior events on record."
        if recap:
            err = (
                f"{recap['forecast_error_pct']:+.1f}% vs forecast"
                if recap.get("forecast_error_pct") is not None else "no prior forecast"
            )
            type_trend = (
                f"{recap['trend_vs_type_pct']:+.1f}% vs {recap['event_type']} average"
                if recap.get("trend_vs_type_pct") is not None else "no type history"
            )
            recap_block = (
                f"LAST EVENT NIGHT ({recap['date']}, {recap['day_of_week']}):\n"
                f"  {recap['event_name']} ({recap['event_type']}) — "
                f"${recap['total_sales']:,} revenue, {recap['attendance']} guests, "
                f"${recap['avg_spend_per_guest']:.2f}/guest, {recap['occupancy_pct']:.0f}% capacity.\n"
                f"  Performance: {type_trend}; {err}."
            )

        next_block = "NEXT NIGHT: nothing scheduled."
        if nxt:
            next_block = (
                f"NEXT SCHEDULED NIGHT ({nxt['date']}, {nxt['day_of_week']}):\n"
                f"  {nxt['event_name']} ({nxt['event_type']}) — "
                f"target ${ (nxt.get('target_revenue') or 0):,} revenue, "
                f"~{nxt.get('target_attendance') or 0} guests, "
                f"${ (nxt.get('target_avg_spend') or 0):.2f}/guest."
            )

        return f"""You are a business analyst for a small bar/lounge (~100 capacity) in Downtown Durham, NC.

METRICS (all events):
{table}

{day_signal}

{recap_block}

{next_block}

SUMMARY:
- Best event: {summary['best_event_name']} (${summary['best_event_sales']:,.0f}, {summary['best_event_type']})
- Weakest event: {summary['weakest_event_name']} (${summary['weakest_event_sales']:,.0f}, {summary['weakest_event_type']})
- Overall avg spend/guest: ${summary['avg_spend_per_guest']:.2f}

TREND (this month {trends.get('period_label','MTD')} vs prior month {trends.get('prior_period_label','')}):
- Revenue ${trends.get('current_revenue',0):,.0f} ({self._pct(trends.get('revenue_delta_pct'))})
- Attendance {trends.get('current_attendance',0):,} ({self._pct(trends.get('attendance_delta_pct'))})
- Avg spend ${trends.get('current_avg_spend',0):.2f} ({self._pct(trends.get('avg_spend_delta_pct'))})

Return ONLY a JSON object — no markdown fences, no commentary:
{{
  "recommendations": [5 specific, actionable strings referencing real event names/numbers],
  "recap_insight": "ONE strong, specific insight about the last event night above (1-2 sentences)",
  "next_insight": "ONE strong, specific suggestion to maximize the next scheduled night above (1-2 sentences)"
}}"""

    @staticmethod
    def _pct(v) -> str:
        return f"{v:+.1f}%" if v is not None else "no prior data"

    # ------------------------------------------------------------------ #
    # Offline fallback
    # ------------------------------------------------------------------ #
    def _rule_based(self, context: dict) -> dict:
        eia = EventIntelligenceAgent()
        eia.metrics = context["metrics"]
        recs = eia._rule_based_recommendations(
            context["summary"], context.get("day_type_matrix")
        )

        recap = context.get("recap")
        recap_insight = None
        if recap:
            if recap.get("trend_vs_type_pct") is not None:
                direction = "above" if recap["trend_vs_type_pct"] >= 0 else "below"
                recap_insight = (
                    f"{recap['event_name']} pulled ${recap['total_sales']:,} — "
                    f"{abs(recap['trend_vs_type_pct'])}% {direction} the typical "
                    f"{recap['event_type']} night."
                )
            else:
                recap_insight = (
                    f"{recap['event_name']} pulled ${recap['total_sales']:,} "
                    f"from {recap['attendance']} guests."
                )

        nxt = (context.get("next_scheduled") or {}).get("next_night")
        next_insight = None
        if nxt:
            next_insight = (
                f"Aim for ${ (nxt.get('target_revenue') or 0):,} on "
                f"{nxt['day_of_week']}'s {nxt['event_name']} — promote early to hit "
                f"~{nxt.get('target_attendance') or 0} guests."
            )

        return {
            "recommendations": recs[:5],
            "recap_insight": recap_insight,
            "next_insight": next_insight,
            "source": "rule_based",
        }


if __name__ == "__main__":
    result = DailyBriefAgent().run()
    print("Source:", result.get("brief_source"), "| cached:", result.get("brief_from_cache"))
    print("\nRECAP INSIGHT:\n ", result.get("recap_insight"))
    print("\nNEXT INSIGHT:\n ", result.get("next_insight"))
    print("\nRECOMMENDATIONS:")
    for r in result.get("recommendations", []):
        print(" -", r)
