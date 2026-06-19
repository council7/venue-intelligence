"""
app/components/kpi_row.py
-------------------------
Custom KPI card row with inline SVG sparklines and a mini donut for Room Fill.
Replaces st.metric with fully branded HTML cards.
"""

from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from app.utils.formatting import fmt_delta


# ── SVG helpers ───────────────────────────────────────────────────────────────

def _sparkline_svg(
    values: list[float],
    color: str = "#c96b7e",
    w: int = 72,
    h: int = 28,
    grad_id: str = "sg",
) -> str:
    """Return an inline SVG sparkline (line + gradient fill area)."""
    if not values or len(values) < 2:
        return f'<svg width="{w}" height="{h}"></svg>'

    mn, mx = min(values), max(values)
    rng = mx - mn or 1.0

    def _pt(i: int, v: float) -> str:
        x = i / (len(values) - 1) * w
        y = h - (v - mn) / rng * (h - 4) - 2   # 2px margin top/bottom
        return f"{x:.1f},{y:.1f}"

    pts = [_pt(i, v) for i, v in enumerate(values)]
    polyline_pts = " ".join(pts)

    first_x, first_y = pts[0].split(",")
    last_x, _ = pts[-1].split(",")
    fill_d = (
        f"M{first_x},{h} L{polyline_pts.replace(' ', ' L')} L{last_x},{h} Z"
    )

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" style="display:block">
  <defs>
    <linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%"   stop-color="{color}" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="{color}" stop-opacity="0.02"/>
    </linearGradient>
  </defs>
  <path d="{fill_d}" fill="url(#{grad_id})"/>
  <polyline points="{polyline_pts}" fill="none" stroke="{color}" stroke-width="1.5"
            stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""


def _donut_svg(
    pct: float,
    w: int = 44,
) -> str:
    """Return an inline SVG mini donut for room fill %."""
    r = 14
    cx = cy = w / 2
    circumference = 2 * math.pi * r
    filled = max(0.0, min(1.0, pct / 100.0)) * circumference
    gap = circumference - filled
    color = "#7ec99a" if pct >= 75 else "#e8b86d"
    text_color = color

    return f"""<svg width="{w}" height="{w}" viewBox="0 0 {w} {w}" xmlns="http://www.w3.org/2000/svg" style="display:block">
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="none"
          stroke="rgba(201,107,126,0.14)" stroke-width="3.5"/>
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="none"
          stroke="{color}" stroke-width="3.5"
          stroke-dasharray="{filled:.2f} {gap:.2f}"
          stroke-linecap="round"
          transform="rotate(-90 {cx} {cy})"/>
  <text x="{cx}" y="{cy + 3.5}" text-anchor="middle"
        font-family="Jost,sans-serif" font-size="7.5" font-weight="500"
        fill="{text_color}">{pct:.0f}%</text>
</svg>"""


# ── Weekly aggregation helpers ─────────────────────────────────────────────────

def _weekly_values(df: pd.DataFrame, col: str, n: int = 10) -> list[float]:
    """Aggregate a metrics column into weekly totals (last n weeks)."""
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
    """Compute weekly average (num / den) for a sparkline."""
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
    result = (valid[num_col] / valid[den_col]).tail(n)
    return result.tolist()


# ── KPI card builder ───────────────────────────────────────────────────────────

def _icon_svg(name: str) -> str:
    """Return a small SVG icon by name."""
    icons: dict[str, str] = {
        "revenue": (
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<line x1="12" y1="1" x2="12" y2="23"/>'
            '<path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>'
            '</svg>'
        ),
        "attendance": (
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>'
            '<circle cx="9" cy="7" r="4"/>'
            '<path d="M23 21v-2a4 4 0 0 0-3-3.87"/>'
            '<path d="M16 3.13a4 4 0 0 1 0 7.75"/>'
            '</svg>'
        ),
        "spend": (
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<rect x="1" y="4" width="22" height="16" rx="2" ry="2"/>'
            '<line x1="1" y1="10" x2="23" y2="10"/>'
            '</svg>'
        ),
        "roomfill": (
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'
            '<polyline points="9 22 9 12 15 12 15 22"/>'
            '</svg>'
        ),
    }
    return icons.get(name, "")


def _kpi_card_html(
    icon_name: str,
    label: str,
    value: str,
    delta_html: str,
    spark_html: str,
    card_id: str = "",
) -> str:
    icon = _icon_svg(icon_name)
    return f"""
<div class="kpi-card" id="kpi-{card_id}">
  <div class="kpi-icon-circle">{icon}</div>
  <div class="kpi-label">{label}</div>
  <div class="kpi-body">
    <div class="kpi-value-wrap">
      <span class="kpi-value">{value}</span>
      {delta_html}
    </div>
    <div class="kpi-spark">{spark_html}</div>
  </div>
</div>"""


def _delta_html(
    delta_str: str | None,
    warn: bool = False,
    window_days: int = 30,
) -> str:
    if delta_str is None:
        return ""
    suffix = f" vs prior {window_days}d"
    if warn:
        cls = "kpi-delta kpi-delta-warn"
        prefix = "⚠ "
        suffix = ""
    elif delta_str.startswith("+"):
        cls = "kpi-delta kpi-delta-pos"
        prefix = "▲ "
    elif delta_str.startswith("-"):
        cls = "kpi-delta kpi-delta-neg"
        prefix = "▼ "
    else:
        cls = "kpi-delta kpi-delta-muted"
        prefix = ""
    return f'<div class="{cls}">{prefix}{delta_str}{suffix}</div>'


# ── Public render function ─────────────────────────────────────────────────────

def render_kpi_row(
    summary: dict,
    trends: dict,
    days: int | None,
    metrics: pd.DataFrame | None = None,
) -> None:
    """Render four branded KPI cards with sparklines."""

    if metrics is None or not isinstance(metrics, pd.DataFrame):
        metrics = pd.DataFrame()

    window = trends.get("window_days", days or 30)

    rev_spark  = _weekly_values(metrics, "total_sales")
    att_spark  = _weekly_values(metrics, "total_attendance")
    spend_spark = _weekly_avg(metrics, "total_sales", "total_attendance")

    cards_html = '<div class="kpi-grid">'

    # ── Revenue ───────────────────────────────────────────────
    rev_val = trends.get("current_revenue", summary.get("total_sales", 0))
    rev_delta = fmt_delta(trends.get("revenue_delta_pct"))
    cards_html += _kpi_card_html(
        icon_name="revenue",
        label="Revenue",
        value=f"${rev_val:,.0f}",
        delta_html=_delta_html(rev_delta, window_days=window),
        spark_html=_sparkline_svg(rev_spark, grad_id="rev_grad"),
        card_id="revenue",
    )

    # ── Attendance ────────────────────────────────────────────
    att_val = trends.get("current_attendance", summary.get("total_attendance", 0))
    att_delta = fmt_delta(trends.get("attendance_delta_pct"))
    cards_html += _kpi_card_html(
        icon_name="attendance",
        label="Attendance",
        value=f"{att_val:,}",
        delta_html=_delta_html(att_delta, window_days=window),
        spark_html=_sparkline_svg(att_spark, grad_id="att_grad"),
        card_id="attendance",
    )

    # ── Avg Spend / Guest ─────────────────────────────────────
    spend_val = trends.get("current_avg_spend", summary.get("avg_spend_per_guest", 0))
    spend_delta = fmt_delta(trends.get("avg_spend_delta_pct"))
    cards_html += _kpi_card_html(
        icon_name="spend",
        label="Avg Spend / Guest",
        value=f"${spend_val:.2f}",
        delta_html=_delta_html(spend_delta, window_days=window),
        spark_html=_sparkline_svg(spend_spark, grad_id="spd_grad"),
        card_id="spend",
    )

    # ── Room Fill ─────────────────────────────────────────────
    room_fill = summary.get("avg_occupancy_pct")
    if room_fill is not None:
        is_below = room_fill < 75
        fill_delta = _delta_html("Below optimal" if is_below else "At capacity", warn=is_below)
        fill_spark = _donut_svg(room_fill)
    else:
        fill_delta = ""
        fill_spark = _sparkline_svg([], grad_id="fill_grad")

    cards_html += _kpi_card_html(
        icon_name="roomfill",
        label="Room Fill",
        value=f"{room_fill:.0f}%" if room_fill is not None else "—",
        delta_html=fill_delta,
        spark_html=fill_spark,
        card_id="roomfill",
    )

    cards_html += "</div>"

    st.markdown(cards_html, unsafe_allow_html=True)
