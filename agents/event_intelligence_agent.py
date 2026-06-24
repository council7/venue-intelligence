"""
agents/event_intelligence_agent.py
-----------------------------------
The first working agent in the system.

WHAT IT DOES (in plain terms):
1. Reads the three sample CSVs (events, sales, traffic) via the db layer.
2. Merges them together so every event has its sales and traffic attached.
3. Calculates the numbers an owner cares about:
      - attendance (how many people came)
      - total sales
      - average spend per guest
      - peak occupancy (fullest the room got)
4. Picks the best and weakest performing events.
5. Writes plain-English recommendations.
6. Returns a tidy DataFrame the dashboard can display.
7. Saves a Markdown report to the reports/ folder.

The class is intentionally broken into small, named steps so each piece is
easy to read, test, and later replace with live data.
"""

import json
from datetime import date, timedelta

import anthropic
import pandas as pd

from database.db import load_events, load_sales, load_traffic
from app.utils.config import get_secret
from reports.report_generator import save_markdown_report

# Below this many observations a (type, day) cell is shown but flagged as
# directional only — the dataset is small and confounded (most event types
# only ever run on one day), so single-event cells must not drive decisions.
MIN_CELL_SAMPLE = 2


class EventIntelligenceAgent:
    """Analyzes past events and produces metrics + recommendations."""

    def __init__(self) -> None:
        # These get filled in as the steps run. Starting as None makes the
        # order-of-operations explicit.
        self.events: pd.DataFrame | None = None
        self.sales: pd.DataFrame | None = None
        self.traffic: pd.DataFrame | None = None
        self.metrics: pd.DataFrame | None = None

    # ------------------------------------------------------------------ #
    # Step 1: Load the raw data
    # ------------------------------------------------------------------ #
    def load_data(self) -> None:
        """Pull the three datasets from the db layer (CSVs for now)."""
        self.events = load_events()
        self.sales = load_sales()
        self.traffic = load_traffic()

    # ------------------------------------------------------------------ #
    # Step 2: Summarize traffic, then merge everything by event_id + date
    # ------------------------------------------------------------------ #
    def merge_data(self) -> pd.DataFrame:
        """
        Join events with sales on [event_id, date]. Attendance and peak
        occupancy live on the events row (via load_events); hourly traffic
        is only merged when those columns are missing (legacy CSV path).
        """
        merged = self.events.merge(self.sales, on=["event_id", "date"], how="left")

        if "attendance" not in merged.columns or "peak_occupancy" not in merged.columns:
            traffic_summary = (
                self.traffic.groupby(["event_id", "date"])
                .agg(attendance=("entries", "sum"),
                     peak_occupancy=("occupancy", "max"))
                .reset_index()
            )
            merged = merged.merge(traffic_summary, on=["event_id", "date"], how="left")

        return merged

    # ------------------------------------------------------------------ #
    # Step 3: Calculate the metrics
    # ------------------------------------------------------------------ #
    def compute_metrics(self) -> pd.DataFrame:
        """Build the per-event metrics table the rest of the app uses."""
        df = self.merge_data()

        # Coerce all numeric columns — psycopg2 can return mixed Python types
        # that pandas treats as object dtype, breaking arithmetic and round().
        for col in ["bar_sales", "food_sales", "attendance", "peak_occupancy", "capacity", "promo_spend"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

        # Total sales = bar + food.
        df["total_sales"] = df["bar_sales"] + df["food_sales"]

        # Average spend per guest. Guard against divide-by-zero if an event
        # somehow recorded zero attendance.
        attendance = df["attendance"].replace(0, float("nan"))
        df["avg_spend_per_guest"] = (df["total_sales"] / attendance).round(2)

        # How full did we get, as a % of capacity? Useful for the owner.
        df["occupancy_pct"] = (
            (df["peak_occupancy"] / df["capacity"]) * 100
        ).round(0)

        # Keep a clean, ordered set of columns for display.
        self.metrics = df[[
            "event_id", "date", "event_name", "event_type", "day_of_week",
            "capacity", "attendance", "peak_occupancy", "occupancy_pct",
            "bar_sales", "food_sales",
            "total_sales", "avg_spend_per_guest", "promo_spend",
        ]].copy()

        return self.metrics

    # ------------------------------------------------------------------ #
    # Step 4: Headline summary (best / weakest / totals)
    # ------------------------------------------------------------------ #
    def summarize(self) -> dict:
        """Reduce the metrics table to the few numbers shown at the top."""
        df = self.metrics

        best = df.loc[df["total_sales"].idxmax()]
        weakest = df.loc[df["total_sales"].idxmin()]
        total_attendance = int(df["attendance"].sum())
        total_sales = float(df["total_sales"].sum())

        return {
            "event_count": int(len(df)),
            "total_attendance": total_attendance,
            "total_sales": total_sales,
            # Spend per guest across ALL events, not an average of averages.
            "avg_spend_per_guest": round(total_sales / total_attendance, 2),
            "best_event_name": best["event_name"],
            "best_event_sales": float(best["total_sales"]),
            "best_event_type": best["event_type"],
            "weakest_event_name": weakest["event_name"],
            "weakest_event_sales": float(weakest["total_sales"]),
            "weakest_event_type": weakest["event_type"],
        }

    # ------------------------------------------------------------------ #
    # Step 5: 30-day vs prior-30-day trend deltas
    # ------------------------------------------------------------------ #
    def compute_trends(self, window_days: int = 30) -> dict:
        """Compare the current window to the prior window on key metrics."""
        df = self.metrics.copy()
        df["date"] = pd.to_datetime(df["date"])

        today = date.today()
        current_start = pd.Timestamp(today - timedelta(days=window_days))
        prior_start = pd.Timestamp(today - timedelta(days=window_days * 2))

        current = df[df["date"] >= current_start]
        prior = df[(df["date"] >= prior_start) & (df["date"] < current_start)]

        def _delta(curr_val, prior_val) -> float | None:
            if prior_val == 0:
                return None
            return round((curr_val - prior_val) / prior_val * 100, 1)

        curr_revenue = float(current["total_sales"].sum())
        prior_revenue = float(prior["total_sales"].sum())

        curr_attendance = int(current["attendance"].sum())
        prior_attendance = int(prior["attendance"].sum())

        curr_spend = (
            round(curr_revenue / curr_attendance, 2) if curr_attendance else 0.0
        )
        prior_spend = (
            round(prior_revenue / prior_attendance, 2) if prior_attendance else 0.0
        )

        return {
            "window_days": window_days,
            "current_revenue": curr_revenue,
            "prior_revenue": prior_revenue,
            "revenue_delta_pct": _delta(curr_revenue, prior_revenue),
            "current_attendance": curr_attendance,
            "prior_attendance": prior_attendance,
            "attendance_delta_pct": _delta(curr_attendance, prior_attendance),
            "current_avg_spend": curr_spend,
            "prior_avg_spend": prior_spend,
            "avg_spend_delta_pct": _delta(curr_spend, prior_spend),
            "current_event_count": int(len(current)),
            "prior_event_count": int(len(prior)),
        }

    # ------------------------------------------------------------------ #
    # Step 6: Per-type revenue forecasts
    # ------------------------------------------------------------------ #
    def compute_forecasts(self, window: int = 4) -> list[dict]:
        """
        For each event type with ≥ 2 occurrences, project the next event's
        expected revenue, attendance, and avg spend using a rolling average
        of the most recent `window` events.  Includes ± 1 std-dev confidence
        and an up/stable/down trend signal.
        """
        df = self.metrics.copy()
        df["date"] = pd.to_datetime(df["date"])

        forecasts = []
        for event_type, group in df.groupby("event_type"):
            group = group.sort_values("date")
            if len(group) < 2:
                continue

            recent = group.tail(window)

            proj_revenue  = float(recent["total_sales"].mean())
            proj_attend   = float(recent["attendance"].mean())
            proj_spend    = float(recent["avg_spend_per_guest"].mean())
            revenue_std   = float(recent["total_sales"].std())

            # Trend: avg of first half vs avg of second half of all data points
            mid = max(1, len(group) // 2)
            first_half_avg  = float(group.head(mid)["total_sales"].mean())
            second_half_avg = float(group.tail(mid)["total_sales"].mean())
            delta = second_half_avg - first_half_avg
            threshold = first_half_avg * 0.05  # 5% band = stable
            if delta > threshold:
                trend = "up"
            elif delta < -threshold:
                trend = "down"
            else:
                trend = "stable"

            # Per-day breakdown: the same format can earn very differently by
            # night (e.g. live_music on Friday vs Sunday). Surface the spread so
            # consumers stop treating a type's average as day-agnostic.
            day_breakdown = []
            for day, dgroup in group.groupby("day_of_week"):
                day_breakdown.append({
                    "day_of_week": day,
                    "n":           int(len(dgroup)),
                    "avg_revenue": round(float(dgroup["total_sales"].mean())),
                    "low_confidence": bool(len(dgroup) < MIN_CELL_SAMPLE),
                })
            day_breakdown.sort(key=lambda d: d["avg_revenue"], reverse=True)

            n_pts = int(len(group))
            forecasts.append({
                "event_type":       event_type,
                "projected_revenue": round(proj_revenue),
                "revenue_std":       round(revenue_std),
                "projected_attendance": round(proj_attend),
                "projected_avg_spend":  round(proj_spend, 2),
                "trend":            trend,
                "data_points":      n_pts,
                "confidence": (
                    "high" if n_pts >= 4
                    else "medium" if n_pts >= MIN_CELL_SAMPLE
                    else "low"
                ),
                "low_confidence":   n_pts < MIN_CELL_SAMPLE,
                "by_day":           day_breakdown,
                "best_day":         day_breakdown[0]["day_of_week"],
            })

        return sorted(forecasts, key=lambda x: x["projected_revenue"], reverse=True)

    # ------------------------------------------------------------------ #
    # Step 7: ROI opportunity summary
    # ------------------------------------------------------------------ #
    def compute_roi_summary(self) -> dict:
        """Quantify the dollar gap between current performance and potential."""
        df = self.metrics.copy()

        total_sales = float(df["total_sales"].sum())
        total_attendance = int(df["attendance"].sum())
        total_promo = float(df["promo_spend"].sum())
        overall_avg_spend = total_sales / total_attendance if total_attendance else 0.0

        # Best avg spend by event type (not individual event — avoids one-off outliers)
        type_avg = (
            df.groupby("event_type")
            .apply(lambda g: g["total_sales"].sum() / g["attendance"].sum()
                   if g["attendance"].sum() > 0 else 0.0)
        )
        best_type_avg_spend = float(type_avg.max())

        # Opportunity = closing the per-guest spend gap across all attendees
        spend_gap = best_type_avg_spend - overall_avg_spend
        opportunity_value = round(spend_gap * total_attendance)

        # Promo ROI: revenue generated per $1 of marketing spend
        promo_roi = round(total_sales / total_promo, 1) if total_promo > 0 else None

        # Capacity opportunity: revenue if under-75% nights reached 80% occupancy
        low_cap = df[df["occupancy_pct"] < 75].copy()
        capacity_opportunity = 0.0
        for _, row in low_cap.iterrows():
            gap_guests = max(0.0, row["capacity"] * 0.80 - row["attendance"])
            if row["avg_spend_per_guest"] > 0:
                capacity_opportunity += gap_guests * row["avg_spend_per_guest"]

        return {
            "opportunity_value":    opportunity_value,
            "spend_gap_per_guest":  round(spend_gap, 2),
            "overall_avg_spend":    round(overall_avg_spend, 2),
            "best_type_avg_spend":  round(best_type_avg_spend, 2),
            "promo_roi":            promo_roi,
            "capacity_opportunity": round(capacity_opportunity),
            "underperforming_count": int(len(low_cap)),
        }

    # ------------------------------------------------------------------ #
    # Step 8: Day-of-week × event-type matrix
    # ------------------------------------------------------------------ #
    def compute_day_type_matrix(self) -> dict:
        """
        Cross-tabulate performance by (event_type, day_of_week).

        Returns descriptive averages per cell with a sample count, plus
        day/type marginals and a "best night per format" summary. Cells with
        fewer than MIN_CELL_SAMPLE observations are flagged low_confidence —
        the data is sparse and type/day are heavily confounded, so the honest
        signal lives in (a) the day marginals and (b) the few formats with
        multi-day coverage.
        """
        df = self.metrics.copy()

        cells = []
        for (etype, day), g in df.groupby(["event_type", "day_of_week"]):
            n = len(g)
            cells.append({
                "event_type":        etype,
                "day_of_week":       day,
                "n":                 int(n),
                "avg_revenue":       round(float(g["total_sales"].mean())),
                "avg_occupancy_pct": round(float(g["occupancy_pct"].mean())),
                "avg_spend":         round(float(g["avg_spend_per_guest"].mean()), 2),
                "low_confidence":    bool(n < MIN_CELL_SAMPLE),
            })
        cells.sort(key=lambda c: c["avg_revenue"], reverse=True)

        def _marginal(col: str) -> dict:
            out = {}
            for key, g in df.groupby(col):
                out[key] = {
                    "n":                 int(len(g)),
                    "avg_revenue":       round(float(g["total_sales"].mean())),
                    "avg_occupancy_pct": round(float(g["occupancy_pct"].mean())),
                }
            return out

        by_day = dict(sorted(
            _marginal("day_of_week").items(),
            key=lambda kv: kv[1]["avg_revenue"], reverse=True,
        ))
        by_type = _marginal("event_type")

        # Best night per format. Prefer cells that clear the sample floor; only
        # fall back to thin cells if a type has no confident cell at all.
        best_day_per_type = {}
        for etype in by_type:
            type_cells = [c for c in cells if c["event_type"] == etype]
            confident = [c for c in type_cells if not c["low_confidence"]]
            pool = confident or type_cells
            best = max(pool, key=lambda c: c["avg_revenue"])
            revs = [c["avg_revenue"] for c in type_cells]
            # How much the best night beats the worst, when ≥2 days observed.
            spread = (
                round(max(revs) / min(revs), 1)
                if len(revs) > 1 and min(revs) > 0 else None
            )
            best_day_per_type[etype] = {
                "best_day":       best["day_of_week"],
                "avg_revenue":    best["avg_revenue"],
                "n":              best["n"],
                "low_confidence": best["low_confidence"],
                "days_observed":  len(type_cells),
                "day_spread_x":   spread,
            }

        return {
            "min_sample":        MIN_CELL_SAMPLE,
            "cells":             cells,
            "by_day":            by_day,
            "by_type":           by_type,
            "best_day_per_type": best_day_per_type,
        }

    # ------------------------------------------------------------------ #
    # Step 9: Day-conditioned slot forecast (cascade)
    # ------------------------------------------------------------------ #
    def forecast_slot(self, event_type: str, day_of_week: str, window: int = 4) -> dict:
        """
        Project a specific (event_type, day_of_week) slot using a cascade:
            type+day  →  type  →  day  →  overall
        falling to the next tier whenever the current one has < MIN_CELL_SAMPLE
        observations. Each tier is recency-weighted by a rolling window of the
        most recent matching events. `basis` records which tier was used so
        callers can communicate confidence honestly.
        """
        df = self.metrics.copy()
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date")

        def _project(subset: pd.DataFrame, basis: str, note: str | None = None) -> dict:
            recent = subset.tail(window)
            result = {
                "event_type":           event_type,
                "day_of_week":          day_of_week,
                "projected_revenue":    round(float(recent["total_sales"].mean())),
                "projected_attendance": round(float(recent["attendance"].mean())),
                "projected_avg_spend":  round(float(recent["avg_spend_per_guest"].mean()), 2),
                "revenue_std":          round(float(recent["total_sales"].std(ddof=0)))
                                        if len(recent) > 1 else 0,
                "basis":                basis,
                "sample_size":          int(len(subset)),
                "low_confidence":       bool(len(subset) < MIN_CELL_SAMPLE),
            }
            if note:
                result["note"] = note
            return result

        exact = df[(df["event_type"] == event_type) & (df["day_of_week"] == day_of_week)]
        if len(exact) >= MIN_CELL_SAMPLE:
            return _project(exact, "type+day")

        type_only = df[df["event_type"] == event_type]
        if len(type_only) >= MIN_CELL_SAMPLE:
            return _project(type_only, "type",
                            f"thin {event_type}/{day_of_week} history; "
                            f"using {event_type} average across days")

        day_only = df[df["day_of_week"] == day_of_week]
        if len(day_only) >= MIN_CELL_SAMPLE:
            return _project(day_only, "day",
                            f"thin {event_type} history; using {day_of_week} average")

        return _project(df, "overall",
                        "insufficient matching history; using overall average")

    # ------------------------------------------------------------------ #
    # Step 10: Recommendations (Claude-powered, rule-based fallback)
    # ------------------------------------------------------------------ #
    @staticmethod
    def _format_day_signal(matrix: dict | None) -> str:
        """Render the day×type matrix as a compact prompt block."""
        if not matrix:
            return ""

        lines = ["DAY-OF-WEEK SIGNAL (best night per format):"]
        best = sorted(
            matrix.get("best_day_per_type", {}).items(),
            key=lambda kv: kv[1]["avg_revenue"], reverse=True,
        )
        for etype, info in best:
            flag = " [directional, thin data]" if info["low_confidence"] else ""
            spread = (
                f", ~{info['day_spread_x']}x its weakest night"
                if info.get("day_spread_x") and info["day_spread_x"] >= 1.5 else ""
            )
            lines.append(
                f"  - {etype}: best on {info['best_day']} "
                f"(${info['avg_revenue']:,}/event{spread}){flag}"
            )

        by_day = matrix.get("by_day", {})
        if by_day:
            day_str = ", ".join(
                f"{d} ${v['avg_revenue']:,}" for d, v in by_day.items()
            )
            lines.append(f"  Revenue by night (all formats): {day_str}")
        lines.append(
            "  NOTE: most formats only ever ran on one night, so type and day "
            "are confounded — only multi-day formats give a true day signal."
        )
        return "\n".join(lines)

    def _build_recommendations_prompt(
        self, summary: dict, trends: dict, day_type_matrix: dict | None = None
    ) -> str:
        table = self.metrics.to_markdown(index=False)
        day_signal = self._format_day_signal(day_type_matrix)
        day_block = f"\n{day_signal}\n" if day_signal else ""
        return f"""You are a business analyst for a small bar/lounge (~100 capacity) in Downtown Durham, NC.

METRICS (all events):
{table}
{day_block}

SUMMARY:
- Best event: {summary['best_event_name']} (${summary['best_event_sales']:,.0f} in sales, type: {summary['best_event_type']})
- Weakest event: {summary['weakest_event_name']} (${summary['weakest_event_sales']:,.0f} in sales, type: {summary['weakest_event_type']})
- Total attendance: {summary['total_attendance']:,} guests across {summary['event_count']} events
- Overall avg spend per guest: ${summary['avg_spend_per_guest']:.2f}

TREND (last {trends['window_days']}d vs prior {trends['window_days']}d):
- Revenue: ${trends['current_revenue']:,.0f} ({f"{trends['revenue_delta_pct']:+.1f}%" if trends['revenue_delta_pct'] is not None else 'no prior data'})
- Attendance: {trends['current_attendance']:,} ({f"{trends['attendance_delta_pct']:+.1f}%" if trends['attendance_delta_pct'] is not None else 'no prior data'})
- Avg spend: ${trends['current_avg_spend']:.2f} ({f"{trends['avg_spend_delta_pct']:+.1f}%" if trends['avg_spend_delta_pct'] is not None else 'no prior data'})
- Events this period: {trends['current_event_count']} vs {trends['prior_event_count']} prior

Generate exactly 5 specific, actionable recommendations the owner can act on this week.
Each recommendation should reference actual event names or numbers from the data above.
Return a JSON array of exactly 5 strings. No keys, no explanation — only the array."""

    def generate_recommendations(
        self,
        summary: dict,
        trends: dict | None = None,
        day_type_matrix: dict | None = None,
    ) -> list[str]:
        api_key = get_secret("ANTHROPIC_API_KEY")
        if not api_key:
            return self._rule_based_recommendations(summary, day_type_matrix)

        try:
            client = anthropic.Anthropic(api_key=api_key)
            prompt = self._build_recommendations_prompt(summary, trends or {
                "window_days": 30,
                "current_revenue": summary["total_sales"],
                "prior_revenue": 0,
                "revenue_delta_pct": None,
                "current_attendance": summary["total_attendance"],
                "prior_attendance": 0,
                "attendance_delta_pct": None,
                "current_avg_spend": summary["avg_spend_per_guest"],
                "avg_spend_delta_pct": None,
                "current_event_count": summary["event_count"],
                "prior_event_count": 0,
            }, day_type_matrix)
            message = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=600,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = message.content[0].text.strip()
            # Strip markdown code fences if present (```json ... ``` or ``` ... ```)
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            return json.loads(raw.strip())
        except Exception:
            return self._rule_based_recommendations(summary, day_type_matrix)

    def _rule_based_recommendations(
        self, summary: dict, day_type_matrix: dict | None = None
    ) -> list[str]:
        """
        Translate the numbers into advice a non-technical owner can act on.
        These are simple rule-based insights — no AI/LLM needed yet, but this
        is exactly where a Claude call could slot in later for richer copy.
        """
        df = self.metrics
        recs: list[str] = []

        # 1) Lean into the best event.
        recs.append(
            f"'{summary['best_event_name']}' was your top earner at "
            f"${summary['best_event_sales']:,.0f}. Consider running more "
            f"'{summary['best_event_type']}' events — they clearly resonate."
        )

        # 2) Highest spend-per-guest may differ from highest total sales.
        top_spend = df.loc[df["avg_spend_per_guest"].idxmax()]
        recs.append(
            f"'{top_spend['event_name']}' had the highest spend per guest "
            f"(${top_spend['avg_spend_per_guest']:.2f}). Smaller, premium "
            f"events can be more profitable per head than packed nights."
        )

        # 3) Capacity insight — are we leaving room on the table or maxing out?
        busiest = df.loc[df["occupancy_pct"].idxmax()]
        if busiest["occupancy_pct"] >= 90:
            recs.append(
                f"'{busiest['event_name']}' hit {busiest['occupancy_pct']:.0f}% "
                f"of capacity. You're near full — test a higher ticket price or "
                f"a second night to capture unmet demand."
            )

        # 4) Address the weakest event.
        recs.append(
            f"'{summary['weakest_event_name']}' was the weakest at "
            f"${summary['weakest_event_sales']:,.0f}. Either rework its format "
            f"and promotion, or replace its slot with a proven event type."
        )

        # 5) Promo efficiency — sales generated per $1 of promo spend.
        df_promo = df[df["promo_spend"] > 0].copy()
        if not df_promo.empty:
            df_promo["sales_per_promo_dollar"] = (
                df_promo["total_sales"] / df_promo["promo_spend"]
            )
            best_promo = df_promo.loc[df_promo["sales_per_promo_dollar"].idxmax()]
            recs.append(
                f"'{best_promo['event_name']}' returned "
                f"${best_promo['sales_per_promo_dollar']:.1f} in sales for every $1 "
                f"of promo spend — your most efficient marketing. Study what worked."
            )
        else:
            recs.append(
                "No promo spend logged yet. Track marketing spend per event "
                "to see which promotions drive the best return."
            )

        # 6) Day-of-week effect — only when a format ran on multiple nights, so
        #    the signal isn't just type/day confounding.
        if day_type_matrix:
            spread_types = [
                (etype, info)
                for etype, info in day_type_matrix.get("best_day_per_type", {}).items()
                if not info["low_confidence"]
                and info.get("day_spread_x")
                and info["day_spread_x"] >= 1.5
            ]
            if spread_types:
                etype, info = max(spread_types, key=lambda x: x[1]["day_spread_x"])
                recs.append(
                    f"'{etype}' events earn about {info['day_spread_x']}x more on "
                    f"{info['best_day']} (${info['avg_revenue']:,}/event) than on "
                    f"their weakest night. Move them to {info['best_day']} where you can."
                )

        return recs

    # ------------------------------------------------------------------ #
    # Derive insights from self.metrics (no DB reload)
    # ------------------------------------------------------------------ #
    def derive_insights(
        self,
        window_days: int = 30,
        use_llm: bool = True,
    ) -> dict:
        """Compute summary, trends, forecasts, ROI, matrix, and recommendations."""
        summary = self.summarize()
        trends = self.compute_trends(window_days=window_days)
        forecasts = self.compute_forecasts()
        roi = self.compute_roi_summary()
        day_type_matrix = self.compute_day_type_matrix()

        if use_llm:
            recommendations = self.generate_recommendations(
                summary, trends, day_type_matrix
            )
        else:
            recommendations = self._rule_based_recommendations(
                summary, day_type_matrix
            )

        return {
            "summary": summary,
            "trends": trends,
            "forecasts": forecasts,
            "roi": roi,
            "day_type_matrix": day_type_matrix,
            "recommendations": recommendations,
        }

    # ------------------------------------------------------------------ #
    # Orchestrator: run the whole pipeline
    # ------------------------------------------------------------------ #
    def run(self, write_report: bool = True) -> dict:
        """
        Run every step in order and return a results bundle:
            {
              "metrics": DataFrame,   # for the dashboard table
              "summary": dict,        # headline numbers
              "recommendations": list[str],
              "report_path": Path | None,
            }
        """
        self.load_data()
        self.compute_metrics()
        insights = self.derive_insights(window_days=30)

        report_path = None
        if write_report:
            report_path = save_markdown_report(
                self.metrics,
                insights["summary"],
                insights["recommendations"],
                insights["day_type_matrix"],
            )

        return {
            "metrics": self.metrics,
            **insights,
            "report_path": report_path,
        }


# Allow running the agent directly from the command line for a quick check:
#   python -m agents.event_intelligence_agent
if __name__ == "__main__":
    agent = EventIntelligenceAgent()
    results = agent.run()

    print("\n=== PER-EVENT METRICS ===")
    print(results["metrics"].to_string(index=False))

    print("\n=== RECOMMENDATIONS ===")
    for r in results["recommendations"]:
        print(f"- {r}")

    if results["report_path"]:
        print(f"\nReport saved to: {results['report_path']}")
