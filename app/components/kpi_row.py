"""KPI metric row."""

import streamlit as st

from app.utils.formatting import fmt_delta


def render_kpi_row(summary: dict, trends: dict, days: int | None) -> None:
    window = trends.get("window_days", days or 30)
    period_label = f"Last {days} days" if days else "All time"
    if days is None:
        st.caption("Trends compare last 30 days vs prior 30 days.")

    st.subheader(period_label)

    avg_occupancy = 0.0
    if summary.get("event_count", 0) > 0 and "metrics" not in summary:
        pass

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric(
        "Revenue",
        f"${trends.get('current_revenue', summary['total_sales']):,.0f}",
        delta=fmt_delta(trends.get("revenue_delta_pct")),
    )
    c2.metric(
        "Attendance",
        f"{trends.get('current_attendance', summary['total_attendance']):,}",
        delta=fmt_delta(trends.get("attendance_delta_pct")),
    )
    c3.metric(
        "Avg spend / guest",
        f"${trends.get('current_avg_spend', summary['avg_spend_per_guest']):.2f}",
        delta=fmt_delta(trends.get("avg_spend_delta_pct")),
    )
    c4.metric(
        "Events",
        trends.get("current_event_count", summary["event_count"]),
        delta=(
            f"{trends.get('current_event_count', 0) - trends.get('prior_event_count', 0):+d} vs prior {window}d"
            if trends.get("prior_event_count") is not None
            else None
        ),
    )

    room_fill = summary.get("avg_occupancy_pct")
    if room_fill is not None:
        fill_delta = "Below optimal" if room_fill < 75 else None
        c5.metric("Room fill", f"{room_fill:.0f}%", delta=fill_delta)
