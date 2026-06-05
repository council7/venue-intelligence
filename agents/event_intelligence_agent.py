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
            "attendance", "peak_occupancy", "occupancy_pct",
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
    # Step 5: Plain-English recommendations
    # ------------------------------------------------------------------ #
    def generate_recommendations(self, summary: dict) -> list[str]:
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
        recommendations = self.generate_recommendations(summary)

        report_path = None
        if write_report:
            report_path = save_markdown_report(
                self.metrics, summary, recommendations
            )

        return {
            "metrics": self.metrics,
            "summary": summary,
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
