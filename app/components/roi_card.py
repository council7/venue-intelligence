"""
app/components/roi_card.py
--------------------------
Revenue opportunity card with rose-petal SVG watermark and icon bullet points.
"""

import streamlit as st


_ROSE_PETAL_SVG = """
<svg width="180" height="180" viewBox="0 0 180 180" xmlns="http://www.w3.org/2000/svg"
     class="roi-watermark">
  <g fill="#c96b7e">
    <!-- Stylised rose petals via overlapping ellipses -->
    <ellipse cx="90" cy="55"  rx="22" ry="40" opacity="0.9"
             transform="rotate(0 90 90)"/>
    <ellipse cx="90" cy="55"  rx="22" ry="40" opacity="0.9"
             transform="rotate(45 90 90)"/>
    <ellipse cx="90" cy="55"  rx="22" ry="40" opacity="0.9"
             transform="rotate(90 90 90)"/>
    <ellipse cx="90" cy="55"  rx="22" ry="40" opacity="0.9"
             transform="rotate(135 90 90)"/>
    <ellipse cx="90" cy="55"  rx="22" ry="40" opacity="0.9"
             transform="rotate(180 90 90)"/>
    <ellipse cx="90" cy="55"  rx="22" ry="40" opacity="0.9"
             transform="rotate(225 90 90)"/>
    <ellipse cx="90" cy="55"  rx="22" ry="40" opacity="0.9"
             transform="rotate(270 90 90)"/>
    <ellipse cx="90" cy="55"  rx="22" ry="40" opacity="0.9"
             transform="rotate(315 90 90)"/>
    <circle cx="90" cy="90" r="14" opacity="1"/>
  </g>
</svg>"""


def _icon_svg(name: str) -> str:
    icons = {
        "gap": (
            '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2.5" stroke-linecap="round">'
            '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/>'
            '<polyline points="17 6 23 6 23 12"/>'
            '</svg>'
        ),
        "promo": (
            '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2.5" stroke-linecap="round">'
            '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>'
            '</svg>'
        ),
        "capacity": (
            '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" '
            'stroke="#c96b7e" stroke-width="2.5" stroke-linecap="round">'
            '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>'
            '<circle cx="9" cy="7" r="4"/>'
            '<line x1="19" y1="8" x2="19" y2="14"/>'
            '<line x1="22" y1="11" x2="16" y2="11"/>'
            '</svg>'
        ),
    }
    return icons.get(name, "")


def _bullet(icon_name: str, html_content: str) -> str:
    icon = _icon_svg(icon_name)
    return (
        f'<div class="roi-bullet">'
        f'<div class="roi-bullet-icon">{icon}</div>'
        f'<span>{html_content}</span>'
        f'</div>'
    )


def render_roi_card(roi: dict) -> None:
    if not roi or roi.get("opportunity_value", 0) <= 0:
        return

    bullets_html = ""

    gap_line = roi.get("spend_gap_per_guest")
    if gap_line is not None:
        bullets_html += _bullet(
            "gap",
            f'<b style="color:#f0d8de;">${gap_line:.2f}</b> avg spend gap per guest '
            f'vs your top-performing event type',
        )

    promo_roi = roi.get("promo_roi")
    if promo_roi:
        bullets_html += _bullet(
            "promo",
            f'<b style="color:#f0d8de;">${promo_roi:.1f}</b> returned per $1 of marketing spend',
        )

    cap_opp = roi.get("capacity_opportunity", 0)
    under_count = roi.get("underperforming_count", 0)
    if cap_opp > 0:
        bullets_html += _bullet(
            "capacity",
            f'<b style="color:#f0d8de;">${cap_opp:,.0f}</b> available by filling '
            f'{under_count} underperforming night(s) to 80% capacity',
        )

    st.markdown(
        f"""
<div class="roi-card">
  {_ROSE_PETAL_SVG}
  <div class="roi-content">
    <div class="roi-headline">${roi['opportunity_value']:,}</div>
    <div class="roi-label">potential additional revenue in the next 30 days</div>
    <hr class="roi-divider"/>
    <div class="roi-bullets">{bullets_html}</div>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )
