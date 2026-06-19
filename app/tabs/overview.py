"""Overview tab — owner command center."""

import streamlit as st

from app.components.charts.bar_food_stacked import render_bar_food_stacked
from app.components.charts.day_type_heatmap import render_day_type_heatmap
from app.components.charts.revenue_timeseries import render_revenue_timeseries
from app.components.focus_list import render_focus_list
from app.components.forecast_widget import render_forecast_widget
from app.components.insight_card import render_insight_card
from app.components.kpi_row import render_kpi_row
from app.components.roi_card import render_roi_card


def _enrich_summary(summary: dict, metrics) -> dict:
    enriched = dict(summary)
    if not metrics.empty and "occupancy_pct" in metrics.columns:
        enriched["avg_occupancy_pct"] = float(metrics["occupancy_pct"].mean())
    return enriched


def render_overview_tab(results: dict) -> None:
    metrics = results["metrics"]

    if not metrics.empty and metrics["event_name"].str.startswith("[TEST]").any():
        test_count = metrics["event_name"].str.startswith("[TEST]").sum()
        st.warning(
            f"**Testing phase active** — {test_count} synthetic test event(s) are included "
            "in this data. Run `python data/test_phase_seed.py --purge` and remove this "
            "banner before final deployment.",
            icon="⚠️",
        )

    if metrics.empty:
        st.info("No events in this period. Use **Log Event** to add your first event.")
        return

    summary = _enrich_summary(results["summary"], metrics)
    trends = results.get("trends", {})
    recommendations = results.get("recommendations", [])
    days = results.get("date_range_days")

    render_kpi_row(summary, trends, days)

    col_roi, col_focus = st.columns([3, 2])
    with col_roi:
        render_roi_card(results.get("roi", {}))
    with col_focus:
        render_focus_list(recommendations, limit=3)

    # Event highlights
    top_spend = metrics.loc[metrics["avg_spend_per_guest"].idxmax()]
    h1, h2, h3 = st.columns(3)
    with h1:
        render_insight_card(
            "Best performer",
            summary["best_event_name"],
            f"${summary['best_event_sales']:,.0f} total revenue",
            variant="positive",
        )
    with h2:
        render_insight_card(
            "Needs attention",
            summary["weakest_event_name"],
            f"${summary['weakest_event_sales']:,.0f} — consider reformat or replace",
            variant="attention",
        )
    with h3:
        render_insight_card(
            "Highest spend / guest",
            top_spend["event_name"],
            f"${top_spend['avg_spend_per_guest']:.2f} per head",
            variant="premium",
        )

    # Phase 2 charts — visible by default
    st.subheader("Patterns & trends")
    chart_left, chart_right = st.columns(2)
    with chart_left:
        render_revenue_timeseries(metrics)
    with chart_right:
        render_bar_food_stacked(metrics)

    render_day_type_heatmap(results.get("day_type_matrix", {}))

    render_forecast_widget(results.get("forecasts", []))

    with st.expander("All recommendations", expanded=False):
        remaining = recommendations[3:] if len(recommendations) > 3 else []
        if remaining:
            for rec in remaining:
                st.markdown(f"- {rec}")
        elif recommendations:
            st.caption("Top 3 shown in This week's focus above.")
            for rec in recommendations:
                st.markdown(f"- {rec}")
        else:
            st.caption("No recommendations for this period.")

    with st.expander("Per-event metrics", expanded=False):
        display_cols = [
            c for c in metrics.columns
            if c not in ("event_id",)
        ]
        st.dataframe(metrics[display_cols], use_container_width=True, hide_index=True)

    if results.get("report_path"):
        st.caption(f"Full report saved to: {results['report_path']}")
