"""
app/components/insight_card.py
--------------------------------
Insight highlight cards with variant icons and mini bar chart SVGs.
"""

from __future__ import annotations

import streamlit as st

from app.utils.safe import h


# ── SVG helpers ───────────────────────────────────────────────────────────────

def _mini_bar_svg(
    values: list[float],
    color: str = "#7ec99a",
    w: int = 64,
    h: int = 24,
) -> str:
    """Return a tiny bar chart SVG for the card bottom-right."""
    if not values:
        return ""
    mx = max(values) or 1.0
    n = len(values)
    slot = w / n
    bar_w = slot * 0.65
    gap = slot * 0.35

    bars = ""
    for i, v in enumerate(values):
        bh = max(2.0, v / mx * h)
        x = i * slot + gap / 2
        y = h - bh
        bars += (
            f'<rect x="{x:.1f}" y="{y:.1f}" '
            f'width="{bar_w:.1f}" height="{bh:.1f}" '
            f'rx="1.5" fill="{color}" opacity="0.82"/>'
        )

    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'xmlns="http://www.w3.org/2000/svg" style="display:block">'
        f'{bars}</svg>'
    )


def _icon_svg(variant: str) -> str:
    icons = {
        "positive": (
            '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" '
            'stroke="#7ec99a" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 '
            '12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>'
            '</svg>'
        ),
        "attention": (
            '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" '
            'stroke="#e8b86d" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="12" cy="12" r="10"/>'
            '<path d="M16 16s-1.5-2-4-2-4 2-4 2"/>'
            '<line x1="9" y1="9" x2="9.01" y2="9"/>'
            '<line x1="15" y1="9" x2="15.01" y2="9"/>'
            '</svg>'
        ),
        "premium": (
            '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M12 2l2.5 7.5H22l-6.5 4.75 2.5 7.75L12 17.5l-6 4.5 2.5-7.75L2 9.5h7.5L12 2z"/>'
            '</svg>'
        ),
    }
    return icons.get(variant, "")


_VARIANT_COLOR = {
    "positive": "#7ec99a",
    "attention": "#e8b86d",
    "premium": "#c96b7e",
}


def render_insight_card(
    label: str,
    title: str,
    value: str,
    variant: str = "neutral",
    bar_values: list[float] | None = None,
) -> None:
    """Render a highlight card with optional mini bar chart.

    Parameters
    ----------
    bar_values:
        Optional list of numeric values for the mini bar chart at the
        bottom-right of the card (e.g. recent per-event revenue figures
        for the highlighted event type).
    """
    variant_class = {
        "positive": "insight-card-positive",
        "attention": "insight-card-attention",
        "premium":   "insight-card-premium",
    }.get(variant, "")

    bar_color = _VARIANT_COLOR.get(variant, "#c96b7e")
    icon_html = _icon_svg(variant)
    bar_html = _mini_bar_svg(bar_values or [], color=bar_color)

    st.markdown(
        f"""
<div class="insight-card {variant_class}">
  <div class="insight-card-header">
    <div class="insight-card-icon-circle">{icon_html}</div>
    <div class="insight-card-label">{h(label)}</div>
  </div>
  <div class="insight-card-title">{h(title)}</div>
  <div class="insight-card-body">
    <div class="insight-card-value">{h(value)}</div>
    <div class="insight-card-minibar">{bar_html}</div>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )
