"""
agents/booking_optimizer_agent.py
----------------------------------
Booking Optimizer — recommends a 3-week event calendar using Claude Opus.

Per-week caching: each Monday-keyed week is stored in optimizer_schedule.
If a week already has suggestions, it is retained untouched.
Opus is only called for weeks that have no stored schedule, keeping usage
to at most one call per new week that rolls into the 3-week horizon.

OUTPUT STRUCTURE:
    {
      "weeks":               list of week dicts (see below),
      "previous_week_events": DataFrame — last week's real events,
      "data_fields_analyzed": int,
      "actuals":             list of actual-vs-predicted matches,
    }

Each week dict:
    {
      "week_start":  date,
      "schedule":    {"week_start": str, "events": [...]},
      "is_new":      bool,
      "generated_at": str,
    }

Each event in schedule:
    {
      "date":              "YYYY-MM-DD",
      "day_of_week":       "Friday",
      "event_type":        "dj",
      "display_name":      "DJ Night",
      "projected_revenue": 3218,
      "key_factor":        "Highest revenue, 95% cap last 3 runs",
    }
"""

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import anthropic
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db import (
    load_events_in_range,
    load_optimizer_weeks,
    save_optimizer_week,
)

_TYPE_DISPLAY = {
    "dj":         "DJ Night",
    "live_music":  "Live Music",
    "trivia":      "Trivia Night",
    "comedy":      "Comedy Night",
    "tasting":     "Wine & Spirits Tasting",
    "open_mic":    "Open Mic",
    "other":       "Other",
}


def _monday_of(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _upcoming_mondays(n: int = 3, from_date: date | None = None) -> list[date]:
    base = _monday_of(from_date or date.today())
    return [base + timedelta(weeks=i) for i in range(n)]


class BookingOptimizerAgent:

    def __init__(self) -> None:
        self._api_key = os.environ.get("ANTHROPIC_API_KEY")

    # ------------------------------------------------------------------ #
    # Public entry point
    # ------------------------------------------------------------------ #
    def run(self, context: dict) -> dict:
        """
        context: the dict returned by EventIntelligenceAgent.run().
        """
        week_starts = _upcoming_mondays()
        week_strs   = [str(w) for w in week_starts]

        cached    = load_optimizer_weeks(week_strs)
        empty     = [w for w in week_starts if str(w) not in cached]

        new_schedules: dict[str, dict] = {}
        if empty and self._api_key:
            new_schedules = self._call_opus(empty, context)
            for ws, sched in new_schedules.items():
                save_optimizer_week(ws, json.dumps(sched))

        # Assemble ordered week list
        weeks = []
        for w in week_starts:
            ws = str(w)
            if ws in new_schedules:
                weeks.append({"week_start": w, "schedule": new_schedules[ws], "is_new": True})
            elif ws in cached:
                weeks.append({"week_start": w, "schedule": cached[ws],       "is_new": False})
            # If no API key and no cache: week omitted gracefully

        # Previous week real events
        prev_monday = _monday_of(date.today()) - timedelta(weeks=1)
        prev_sunday = prev_monday + timedelta(days=6)
        prev_events = load_events_in_range(str(prev_monday), str(prev_sunday))

        # Actual vs predicted matching
        actuals = self._match_actuals(weeks, context["metrics"])

        # Data fields = total cells in the metrics DataFrame passed to Claude
        data_fields = int(context["metrics"].shape[0] * context["metrics"].shape[1])

        return {
            "weeks":               weeks,
            "previous_week_events": prev_events,
            "data_fields_analyzed": data_fields,
            "actuals":             actuals,
            "has_api_key":         bool(self._api_key),
        }

    # ------------------------------------------------------------------ #
    # Opus call
    # ------------------------------------------------------------------ #
    def _call_opus(self, empty_weeks: list[date], context: dict) -> dict[str, dict]:
        prompt   = self._build_prompt(empty_weeks, context)
        client   = anthropic.Anthropic(api_key=self._api_key)
        message  = client.messages.create(
            model="claude-opus-4-8",
            max_tokens=1800,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        result = json.loads(raw.strip())
        return {w["week_start"]: w for w in result["weeks"]}

    def _build_prompt(self, empty_weeks: list[date], context: dict) -> str:
        weeks_block = "\n".join(
            f"  - {w.isoformat()}  "
            f"({w.strftime('%A %b %d')} – {(w + timedelta(days=6)).strftime('%A %b %d')})"
            for w in empty_weeks
        )
        metrics_md = context["metrics"].to_markdown(index=False)
        forecasts  = context.get("forecasts", [])
        trends     = context.get("trends", {})
        roi        = context.get("roi", {})

        forecast_lines = "\n".join(
            f"  {f['event_type']:<12} proj ${f['projected_revenue']:>5,} ± ${f['revenue_std']:,}"
            f"  {f['trend']} trend  {f['data_points']} occurrences"
            for f in forecasts
        )
        rev_delta = (
            f"{trends['revenue_delta_pct']:+.1f}%" if trends.get("revenue_delta_pct") is not None
            else "no prior data"
        )

        return f"""You are a scheduling advisor for a small bar/lounge (~100 capacity) in Downtown Durham, NC.

Build an optimized event schedule for these weeks (Monday–Sunday):
{weeks_block}

HISTORICAL METRICS (all logged events):
{metrics_md}

PER-TYPE REVENUE FORECASTS:
{forecast_lines}

TRENDS — last 30d vs prior 30d:
  Revenue: ${trends.get('current_revenue', 0):,.0f} ({rev_delta})
  Avg spend/guest: ${trends.get('current_avg_spend', 0):.2f}

ROI CONTEXT:
  Promo ROI: ${roi.get('promo_roi', 0)} per $1 spent
  Spend gap: ${roi.get('spend_gap_per_guest', 0):.2f}/guest vs best type

SCHEDULING RULES:
  - 3–4 events per week; prioritise Friday and Saturday nights
  - Do not schedule the same event_type on back-to-back days
  - Balance high-revenue types (dj, tasting) with lower-overhead types (trivia, comedy)
  - key_factor must be ≤ 8 words explaining the primary selection reason

Return ONLY a JSON object — no explanation, no markdown fences:
{{
  "weeks": [
    {{
      "week_start": "YYYY-MM-DD",
      "events": [
        {{
          "date":              "YYYY-MM-DD",
          "day_of_week":       "Saturday",
          "event_type":        "dj",
          "display_name":      "DJ Night",
          "projected_revenue": 3218,
          "key_factor":        "Highest revenue, near-capacity every run"
        }}
      ]
    }}
  ]
}}"""

    # ------------------------------------------------------------------ #
    # Actual vs predicted
    # ------------------------------------------------------------------ #
    def _match_actuals(self, weeks: list[dict], metrics: pd.DataFrame) -> list[dict]:
        matches = []
        for week in weeks:
            for event in week["schedule"].get("events", []):
                pred_date = event["date"]
                real = metrics[metrics["date"] == pred_date]
                if real.empty:
                    continue
                row = real.iloc[0]
                actual_rev = float(row["total_sales"])
                pred_rev   = float(event["projected_revenue"])
                matches.append({
                    "date":              pred_date,
                    "predicted_type":    event["event_type"],
                    "predicted_revenue": pred_rev,
                    "actual_type":       row["event_type"],
                    "actual_revenue":    actual_rev,
                    "actual_attendance": int(row["attendance"]),
                    "revenue_delta":     round(actual_rev - pred_rev),
                    "revenue_delta_pct": round((actual_rev - pred_rev) / pred_rev * 100, 1)
                                        if pred_rev else None,
                })
        return matches
