"""Event-type forecast widget with confidence badges."""

import streamlit as st

from app.utils.constants import TYPE_DISPLAY


_TREND_LABEL = {
    "up": "↑ trending up",
    "down": "↓ trending down",
    "stable": "→ stable",
}
_TREND_CLASS = {
    "up": "forecast-trend-up",
    "down": "forecast-trend-down",
    "stable": "forecast-trend-stable",
}


def _confidence_badge_html(confidence: str) -> str:
    return (
        f'<span class="confidence-badge confidence-{confidence}">{confidence}</span>'
    )


def render_forecast_widget(forecasts: list[dict]) -> None:
    if not forecasts:
        return

    st.subheader("Next event forecasts")
    st.caption("Projected performance based on historical averages per event type.")

    rows_html = ""
    for f in forecasts:
        label = TYPE_DISPLAY.get(
            f["event_type"], f["event_type"].replace("_", " ").title()
        )
        trend_cls = _TREND_CLASS[f["trend"]]
        trend_lbl = _TREND_LABEL[f["trend"]]
        pts_label = f"{f['data_points']} event{'s' if f['data_points'] != 1 else ''}"
        confidence = f.get("confidence", "medium")
        badge = _confidence_badge_html(confidence)
        best_day = f.get("best_day", "")
        day_hint = f" · best on {best_day}" if best_day else ""

        rows_html += f"""
<div class="forecast-row">
  <span class="forecast-type">{label}{badge}</span>
  <span class="forecast-revenue">${f['projected_revenue']:,}
    <span style="color:#6a5060;font-size:0.75rem;">± ${f['revenue_std']:,}</span></span>
  <span class="forecast-sub">~{f['projected_attendance']:.0f} guests
    · ${f['projected_avg_spend']:.2f}/guest{day_hint}</span>
  <span class="{trend_cls}">{trend_lbl}</span>
  <span class="forecast-pts">{pts_label}</span>
</div>"""

    st.markdown(
        f'<div style="margin:0.5rem 0 1.5rem;">{rows_html}</div>',
        unsafe_allow_html=True,
    )
