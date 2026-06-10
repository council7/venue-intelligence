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
import os
from datetime import date, timedelta

import anthropic
import pandas as pd

from database.db import load_events, load_sales, load_traffic
from reports.report_generator import save_markdown_report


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
        Traffic is hourly (many rows per event), so first we collapse it to
        one row per event:
            - attendance     = total people who entered (sum of `entries`)
            - peak_occupancy = the fullest the room got (max of `occupancy`)
        Then we join events + sales + that traffic summary on [event_id, date].
        """
        traffic_summary = (
            self.traffic.groupby(["event_id", "date"])
            .agg(attendance=("entries", "sum"),
                 peak_occupancy=("occupancy", "max"))
            .reset_index()
        )

        # Merge step by step on the shared keys. `how="left"` keeps every event
        # even if (one day) a sales or traffic row is missing.
        merged = self.events.merge(self.sales, on=["event_id", "date"], how="left")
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

            forecasts.append({
                "event_type":       event_type,
                "projected_revenue": round(proj_revenue),
                "revenue_std":       round(revenue_std),
                "projected_attendance": round(proj_attend),
                "projected_avg_spend":  round(proj_spend, 2),
                "trend":            trend,
                "data_points":      int(len(group)),
            })

        return sorted(forecasts, key=lambda x: x["projected_revenue"], reverse=True)

    # ------------------------------------------------------------------ #
    # Step 7: Previous week actual vs historical average
    # ------------------------------------------------------------------ #
    def compute_previous_week_vs_historical(self) -> list[dict]:
        """
        For each event logged in the previous Mon–Sun week, compare actual
        revenue and attendance against the historical average of all prior
        events of the same type.  Returns an empty list when no events fall
        in the previous week.
        """
        df = self.metrics.copy()
        df["date"] = pd.to_datetime(df["date"])

        today = date.today()
        prev_monday = pd.Timestamp(today - timedelta(days=today.weekday() + 7))
        prev_sunday = prev_monday + pd.Timedelta(days=6)

        prev_week = df[(df["date"] >= prev_monday) & (df["date"] <= prev_sunday)]
        if prev_week.empty:
            return []

        rows = []
        for _, row in prev_week.sort_values("date").iterrows():
            prior = df[
                (df["event_type"] == row["event_type"]) &
                (df["date"] < prev_monday)
            ]

            if prior.empty:
                hist_avg_revenue    = None
                hist_avg_attendance = None
                revenue_delta       = None
                revenue_delta_pct   = None
            else:
                hist_avg_revenue    = float(prior["total_sales"].mean())
                hist_avg_attendance = float(prior["attendance"].mean())
                revenue_delta       = float(row["total_sales"]) - hist_avg_revenue
                revenue_delta_pct   = (
                    round(revenue_delta / hist_avg_revenue * 100, 1)
                    if hist_avg_revenue else None
                )

            rows.append({
                "date":               str(row["date"].date()),
                "event_name":         row["event_name"],
                "event_type":         row["event_type"],
                "actual_revenue":     float(row["total_sales"]),
                "actual_attendance":  int(row["attendance"]),
                "hist_avg_revenue":   round(hist_avg_revenue)   if hist_avg_revenue   is not None else None,
                "hist_avg_attendance": round(hist_avg_attendance) if hist_avg_attendance is not None else None,
                "revenue_delta":      round(revenue_delta)      if revenue_delta      is not None else None,
                "revenue_delta_pct":  revenue_delta_pct,
                "hist_sample_size":   int(len(prior)),
            })

        return rows

    # ------------------------------------------------------------------ #
    # Step 8: ROI opportunity summary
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
    # Step 7: Recommendations (Claude-powered, rule-based fallback)
    # ------------------------------------------------------------------ #
    def _build_recommendations_prompt(self, summary: dict, trends: dict) -> str:
        table = self.metrics.to_markdown(index=False)
        return f"""You are a business analyst for a small bar/lounge (~100 capacity) in Downtown Durham, NC.

METRICS (all events):
{table}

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

    def generate_recommendations(self, summary: dict, trends: dict | None = None) -> list[str]:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return self._rule_based_recommendations(summary)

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
            })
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
            return self._rule_based_recommendations(summary)

    def _rule_based_recommendations(self, summary: dict) -> list[str]:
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
        df_promo["sales_per_promo_dollar"] = (
            df_promo["total_sales"] / df_promo["promo_spend"]
        )
        best_promo = df_promo.loc[df_promo["sales_per_promo_dollar"].idxmax()]
        recs.append(
            f"'{best_promo['event_name']}' returned "
            f"${best_promo['sales_per_promo_dollar']:.1f} in sales for every $1 "
            f"of promo spend — your most efficient marketing. Study what worked."
        )

        return recs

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
        summary = self.summarize()
        trends = self.compute_trends()
        forecasts = self.compute_forecasts()
        prev_week = self.compute_previous_week_vs_historical()
        roi = self.compute_roi_summary()
        recommendations = self.generate_recommendations(summary, trends)

        report_path = None
        if write_report:
            report_path = save_markdown_report(
                self.metrics, summary, recommendations
            )

        return {
            "metrics": self.metrics,
            "summary": summary,
            "trends": trends,
            "forecasts": forecasts,
            "prev_week": prev_week,
            "roi": roi,
            "recommendations": recommendations,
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
