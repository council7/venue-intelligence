"""
Custom KPI card row — one card per Streamlit column to avoid HTML sanitizer
breaking nested divs in a single st.markdown block.
"""

from __future__ import annotations

import html
import math

import pandas as pd
import streamlit as st

from app.utils.formatting import fmt_delta


def _sparkline_svg(
    values: list[float],
    color: str = "#c96b7e",
    w: int = 72,
    h: int = 28,
    grad_id: str = "sg",
) -> str:
    if not values or len(values) < 2:
        return f'<svg width="{w}" height="{h}" aria-hidden="true"></svg>'

    mn, mx = min(values), max(values)
    rng = mx - mn or 1.0

    def _pt(i: int, v: float) -> str:
        x = i / (len(values) - 1) * w
        y = h - (v - mn) / rng * (h - 4) - 2
        return f"{x:.1f},{y:.1f}"

    pts = [_pt(i, v) for i, v in enumerate(values)]
    polyline_pts = " ".join(pts)
    first_x, _ = pts[0].split(",")
    last_x, _ = pts[-1].split(",")
    fill_d = f"M{first_x},{h} L{polyline_pts.replace(' ', ' L')} L{last_x},{h} Z"

    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        f'<defs><linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{color}" stop-opacity="0.38"/>'
        f'<stop offset="100%" stop-color="{color}" stop-opacity="0.02"/>'
        f'</linearGradient></defs>'
        f'<path d="{fill_d}" fill="url(#{grad_id})"/>'
        f'<polyline points="{polyline_pts}" fill="none" stroke="{color}" '
        f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )


def _donut_svg(pct: float, w: int = 44) -> str:
    r = 14
    cx = cy = w / 2
    circumference = 2 * math.pi * r
    filled = max(0.0, min(1.0, pct / 100.0)) * circumference
    gap = circumference - filled
    color = "#7ec99a" if pct >= 75 else "#e8b86d"

    return (
        f'<svg width="{w}" height="{w}" viewBox="0 0 {w} {w}" '
        f'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
        f'stroke="rgba(201,107,126,0.14)" stroke-width="3.5"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
        f'stroke-width="3.5" stroke-dasharray="{filled:.2f} {gap:.2f}" '
        f'stroke-linecap="round" transform="rotate(-90 {cx} {cy})"/>'
        f'<text x="{cx}" y="{cy + 3.5}" text-anchor="middle" '
        f'font-family="Jost,sans-serif" font-size="7.5" font-weight="500" '
        f'fill="{color}">{pct:.0f}%</text></svg>'
    )


def _weekly_values(df: pd.DataFrame, col: str, n: int = 10) -> list[float]:
    if df.empty or col not in df.columns:
        return []
    d = df.copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    d = d.dropna(subset=["date"])
    if d.empty:
        return []
    d["week"] = d["date"].dt.to_period("W")
    return d.groupby("week")[col].sum().tail(n).tolist()


def _weekly_avg(df: pd.DataFrame, num_col: str, den_col: str, n: int = 10) -> list[float]:
    if df.empty or num_col not in df.columns or den_col not in df.columns:
        return []
    d = df.copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    d = d.dropna(subset=["date"])
    if d.empty:
        return []
    d["week"] = d["date"].dt.to_period("W")
    weekly = d.groupby("week")[[num_col, den_col]].sum()
    valid = weekly[weekly[den_col] > 0]
    return (valid[num_col] / valid[den_col]).tail(n).tolist()


def _icon_svg(name: str) -> str:
    icons = {
        "revenue": (
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round">'
            '<line x1="12" y1="1" x2="12" y2="23"/>'
            '<path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>'
        ),
        "attendance": (
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round">'
            '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>'
            '<circle cx="9" cy="7" r="4"/>'
            '<path d="M23 21v-2a4 4 0 0 0-3-3.87"/>'
            '<path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>'
        ),
        "spend": (
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round">'
            '<rect x="1" y="4" width="22" height="16" rx="2"/>'
            '<line x1="1" y1="10" x2="23" y2="10"/></svg>'
        ),
        "roomfill": (
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round">'
            '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'
            '<polyline points="9 22 9 12 15 12 15 22"/></svg>'
        ),
    }
    return icons.get(name, "")


def _delta_html(
    delta_str: str | None,
    warn: bool = False,
    window_days: int = 30,
) -> str:
    if delta_str is None:
        return ""
    suffix = f" vs prior {window_days}d"
    if warn:
        cls, prefix, suffix = "kpi-delta-warn", "⚠ ", ""
    elif delta_str.startswith("+"):
        cls, prefix = "kpi-delta-pos", "▲ "
    elif delta_str.startswith("-"):
        cls, prefix = "kpi-delta-neg", "▼ "
    else:
        cls, prefix = "kpi-delta-muted", ""
    text = html.escape(f"{prefix}{delta_str}{suffix}")
    return f'<span class="kpi-delta {cls}">{text}</span>'


def _kpi_card_html(
    icon_name: str,
    label: str,
    value: str,
    delta_html: str,
    spark_html: str,
) -> str:
    """Single self-contained card — rendered in its own st.markdown call."""
    safe_label = html.escape(label.upper())
    safe_value = html.escape(value)
    return (
        f'<div class="kpi-card">'
        f'<div class="kpi-icon-circle">{_icon_svg(icon_name)}</div>'
        f'<div class="kpi-label">{safe_label}</div>'
        f'<div class="kpi-body">'
        f'<div class="kpi-value-wrap">'
        f'<span class="kpi-value">{safe_value}</span>'
        f'{delta_html}'
        f'</div>'
        f'<div class="kpi-spark">{spark_html}</div>'
        f'</div>'
        f'</div>'
    )


def _render_one_card(html: str) -> None:
    st.markdown(html, unsafe_allow_html=True)


def render_kpi_row(
    summary: dict,
    trends: dict,
    days: int | None,
    metrics: pd.DataFrame | None = None,
) -> None:
    if metrics is None or not isinstance(metrics, pd.DataFrame):
        metrics = pd.DataFrame()

    window = trends.get("window_days", days or 30)

    rev_val = trends.get("current_revenue", summary.get("total_sales", 0))
    att_val = trends.get("current_attendance", summary.get("total_attendance", 0))
    spend_val = trends.get("current_avg_spend", summary.get("avg_spend_per_guest", 0))
    room_fill = summary.get("avg_occupancy_pct")

    cards = [
        _kpi_card_html(
            "revenue",
            "Revenue",
            f"${rev_val:,.0f}",
            _delta_html(fmt_delta(trends.get("revenue_delta_pct")), window_days=window),
            _sparkline_svg(_weekly_values(metrics, "total_sales"), grad_id="rev_grad"),
        ),
        _kpi_card_html(
            "attendance",
            "Attendance",
            f"{att_val:,}",
            _delta_html(fmt_delta(trends.get("attendance_delta_pct")), window_days=window),
            _sparkline_svg(_weekly_values(metrics, "total_attendance"), grad_id="att_grad"),
        ),
        _kpi_card_html(
            "spend",
            "Avg Spend / Guest",
            f"${spend_val:.2f}",
            _delta_html(fmt_delta(trends.get("avg_spend_delta_pct")), window_days=window),
            _sparkline_svg(
                _weekly_avg(metrics, "total_sales", "total_attendance"),
                grad_id="spd_grad",
            ),
        ),
    ]

    if room_fill is not None:
        is_below = room_fill < 75
        cards.append(
            _kpi_card_html(
                "roomfill",
                "Room Fill",
                f"{room_fill:.0f}%",
                _delta_html("Below optimal" if is_below else "At capacity", warn=is_below),
                _donut_svg(room_fill),
            )
        )
    else:
        cards.append(
            _kpi_card_html(
                "roomfill",
                "Room Fill",
                "—",
                "",
                _sparkline_svg([], grad_id="fill_grad"),
            )
        )

    c1, c2, c3, c4 = st.columns(4, gap="small")
    for col, card_html in zip((c1, c2, c3, c4), cards):
        with col:
            _render_one_card(card_html)
