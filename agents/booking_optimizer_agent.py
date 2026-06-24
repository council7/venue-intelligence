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
import sys
from datetime import date, timedelta
from pathlib import Path

import anthropic
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.utils.config import get_secret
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


# Prime booking nights, used when probing untested (type, day) combinations.
_PRIME_NIGHTS = ["Friday", "Saturday", "Sunday"]


def _monday_of(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _upcoming_mondays(n: int = 3, from_date: date | None = None) -> list[date]:
    base = _monday_of(from_date or date.today())
    return [base + timedelta(weeks=i) for i in range(n)]


class BookingOptimizerAgent:

    def __init__(self) -> None:
        self._api_key = get_secret("ANTHROPIC_API_KEY")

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
        error_message: str | None = None
        if empty and self._api_key:
            try:
                new_schedules = self._call_opus(empty, context)
                for ws, sched in new_schedules.items():
                    save_optimizer_week(ws, json.dumps(sched))
            except anthropic.AuthenticationError:
                error_message = (
                    "Invalid ANTHROPIC_API_KEY. Check that the key is correct and active."
                )
            except anthropic.APIError as exc:
                error_message = f"Claude API error: {exc}"
            except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
                error_message = f"Could not parse optimizer schedule: {exc}"
            except Exception as exc:
                error_message = f"Optimizer failed: {exc}"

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
            "error_message":       error_message,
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

    @staticmethod
    def _matrix_block(matrix: dict) -> str:
        """Render the day×type matrix: best night per format + day marginal."""
        if not matrix:
            return ""
        lines = ["DAY x TYPE PERFORMANCE (historical averages):"]
        best = sorted(
            matrix.get("best_day_per_type", {}).items(),
            key=lambda kv: kv[1]["avg_revenue"], reverse=True,
        )
        for etype, info in best:
            flags = ""
            if info["low_confidence"]:
                flags += " [thin data - directional only]"
            elif info["days_observed"] == 1:
                flags += " [only ever run this night - day effect unconfirmed]"
            spread = (
                f", ~{info['day_spread_x']}x its weakest night"
                if info.get("day_spread_x") and info["day_spread_x"] >= 1.5 else ""
            )
            lines.append(
                f"  - {etype}: best on {info['best_day']} "
                f"(${info['avg_revenue']:,}/event{spread}){flags}"
            )
        by_day = matrix.get("by_day", {})
        if by_day:
            lines.append(
                "  Revenue by night (all formats): "
                + ", ".join(
                    f"{d} ${v['avg_revenue']:,} ({v['avg_occupancy_pct']:.0f}% occ)"
                    for d, v in by_day.items()
                )
            )
        return "\n".join(lines)

    @staticmethod
    def _untested_block(context: dict) -> str:
        """
        Use forecast_slot to project high-value single-day formats onto prime
        nights they've never run — the candidates for a de-confounding test.
        """
        matrix = context.get("day_type_matrix") or {}
        best = matrix.get("best_day_per_type", {})
        candidates = sorted(
            [(t, i) for t, i in best.items()
             if i["days_observed"] == 1 and not i["low_confidence"]],
            key=lambda x: x[1]["avg_revenue"], reverse=True,
        )
        if not candidates:
            return ""

        # forecast_slot only reads .metrics, so bind it to the already-computed
        # metrics table rather than re-running the whole agent.
        from agents.event_intelligence_agent import EventIntelligenceAgent
        eia = EventIntelligenceAgent()
        eia.metrics = context["metrics"]

        lines = [
            "UNTESTED SLOTS (type/day never run together - candidates for ONE "
            "de-confounding experiment):"
        ]
        for etype, info in candidates[:3]:
            alt = next((d for d in _PRIME_NIGHTS if d != info["best_day"]), None)
            if not alt:
                continue
            f = eia.forecast_slot(etype, alt)
            lines.append(
                f"  {etype} on {alt}: projected ${f['projected_revenue']:,} "
                f"(basis={f['basis']}) - currently only run on {info['best_day']}"
            )
        return "\n".join(lines)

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
            f"  {f['trend']} trend  best night: {f.get('best_day', 'n/a')}"
            f"  {f['data_points']} occurrences"
            for f in forecasts
        )
        matrix_block   = self._matrix_block(context.get("day_type_matrix") or {})
        untested_block = self._untested_block(context)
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

{matrix_block}

{untested_block}

TRENDS — last 30d vs prior 30d:
  Revenue: ${trends.get('current_revenue', 0):,.0f} ({rev_delta})
  Avg spend/guest: ${trends.get('current_avg_spend', 0):.2f}

ROI CONTEXT:
  Promo ROI: ${roi.get('promo_roi', 0)} per $1 spent
  Spend gap: ${roi.get('spend_gap_per_guest', 0):.2f}/guest vs best type

SCHEDULING RULES:
  - 3–4 events per week; Friday and Saturday are the strongest revenue nights
  - Use the DAY x TYPE table to match each format to its best night. Do NOT
    schedule a format on a night where its historical average is >30% below its
    best night (e.g. live_music on Sunday)
  - Confidence matters: treat [thin data] and [day effect unconfirmed] numbers
    as weak priors, not certainties — don't over-fit to a single observation
  - Do not schedule the same event_type on back-to-back days
  - Balance high-revenue types (dj, tasting) with lower-overhead types (trivia, comedy)
  - You MAY include at most ONE de-confounding experiment from UNTESTED SLOTS
    across the whole horizon. If you do, set its key_factor to "experiment: ..."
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
