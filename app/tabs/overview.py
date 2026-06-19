"""
app/tabs/overview.py
---------------------
Overview tab — command centre.

Section order (matches mockup):
  1. KPI row (4 cards)
  2. Row 2 60/40: Revenue Opportunity | This Week's Focus
  3. Row 3 50/50: Best Night by Format heatmap | Revenue Trend
  4. Row 4 3-cols: Best performer | Needs attention | Highest spend/guest
  5. Expanders: forecasts, bar/food breakdown, all recommendations, raw data
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.charts.bar_food_stacked import render_bar_food_stacked
from app.components.charts.day_type_heatmap import render_day_type_heatmap
from app.components.charts.revenue_timeseries import render_revenue_timeseries
from app.components.focus_list import render_focus_list
from app.components.forecast_widget import render_forecast_widget
from app.components.insight_card import render_insight_card
from app.components.kpi_row import render_kpi_row
from app.components.roi_card import render_roi_card


def _enrich_summary(summary: dict, metrics: pd.DataFrame) -> dict:
    enriched = dict(summary)
    if not metrics.empty and "occupancy_pct" in metrics.columns:
        enriched["avg_occupancy_pct"] = float(metrics["occupancy_pct"].mean())
    return enriched


def _section_label(text: str) -> None:
    st.markdown(
        f'<div class="vi-section-label">{text}</div>',
        unsafe_allow_html=True,
    )


def _event_bar_values(metrics: pd.DataFrame, event_name: str, n: int = 6) -> list[float]:
    """Return recent total_sales values for a given event name (for mini bars)."""
    if metrics.empty or "event_name" not in metrics.columns:
        return []
    subset = (
        metrics[metrics["event_name"] == event_name]["total_sales"]
        .tail(n)
        .tolist()
    )
    return subset if subset else []


def render_overview_tab(results: dict) -> None:
    metrics: pd.DataFrame = results["metrics"]

    # ── Test-phase banner ─────────────────────────────────────
    if not metrics.empty and metrics["event_name"].str.startswith("[TEST]").any():
        test_count = int(metrics["event_name"].str.startswith("[TEST]").sum())
        st.warning(
            f"**Testing phase active** — {test_count} synthetic test event(s) included. "
            "Run `python data/test_phase_seed.py --purge` before final deployment.",
            icon="⚠️",
        )

    if metrics.empty:
        st.info("No events in this period. Use **Log Event** to add your first event.")
        return

    summary    = _enrich_summary(results["summary"], metrics)
    trends     = results.get("trends", {})
    recommendations = results.get("recommendations", [])

    # ── ROW 1 — KPI cards ─────────────────────────────────────
    render_kpi_row(summary, trends, results.get("date_range_days"), metrics=metrics)

    # ── ROW 2 — Revenue Opportunity (60) + This Week's Focus (40) ──
    col_roi, col_focus = st.columns([3, 2])
    with col_roi:
        render_roi_card(results.get("roi", {}))
    with col_focus:
        render_focus_list(recommendations, limit=3)

    # ── ROW 3 — Heatmap (50) + Revenue Trend (50) ─────────────
    _section_label("Patterns &amp; Trends")
    chart_left, chart_right = st.columns(2)
    with chart_left:
        render_day_type_heatmap(results.get("day_type_matrix", {}))
    with chart_right:
        render_revenue_timeseries(metrics)

    # ── ROW 4 — Insight highlight cards ───────────────────────
    _section_label("Event Highlights")

    top_spend_row = metrics.loc[metrics["avg_spend_per_guest"].idxmax()]

    h1, h2, h3 = st.columns(3)

    best_bars = _event_bar_values(metrics, summary.get("best_event_name", ""))
    with h1:
        render_insight_card(
            "Best Performing Event",
            summary["best_event_name"],
            f"${summary['best_event_sales']:,.0f} total revenue",
            variant="positive",
            bar_values=best_bars,
        )

    worst_bars = _event_bar_values(metrics, summary.get("weakest_event_name", ""))
    with h2:
        render_insight_card(
            "Needs Attention",
            summary["weakest_event_name"],
            f"${summary['weakest_event_sales']:,.0f} — consider reformat or replace",
            variant="attention",
            bar_values=worst_bars,
        )

    spend_bars = _event_bar_values(metrics, top_spend_row["event_name"])
    with h3:
        render_insight_card(
            "Highest Spend / Guest",
            top_spend_row["event_name"],
            f"${top_spend_row['avg_spend_per_guest']:.2f} per head",
            variant="premium",
            bar_values=spend_bars,
        )

    # ── Expanders (secondary detail) ──────────────────────────
    with st.expander("Next event forecasts", expanded=False):
        render_forecast_widget(results.get("forecasts", []))

    with st.expander("Bar vs food breakdown", expanded=False):
        render_bar_food_stacked(metrics)

    with st.expander("All recommendations", expanded=False):
        remaining = recommendations[3:] if len(recommendations) > 3 else []
        items = remaining or recommendations
        if items:
            for rec in items:
                st.markdown(f"- {rec}")
        else:
            st.caption("No recommendations for this period.")

    with st.expander("Per-event metrics", expanded=False):
        display_cols = [c for c in metrics.columns if c not in ("event_id",)]
        st.dataframe(metrics[display_cols], use_container_width=True, hide_index=True)

    if results.get("report_path"):
        st.caption(f"Full report saved to: {results['report_path']}")
