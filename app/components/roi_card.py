"""ROI opportunity card."""

import streamlit as st


def render_roi_card(roi: dict) -> None:
    if not roi or roi.get("opportunity_value", 0) <= 0:
        return

    promo_line = (
        f'<b>${roi["promo_roi"]:.1f}</b> returned per $1 of marketing spend'
        if roi.get("promo_roi") else ""
    )
    cap_line = (
        f'<b>${roi["capacity_opportunity"]:,.0f}</b> available by filling '
        f'{roi["underperforming_count"]} underperforming night(s) to 80% capacity'
        if roi.get("capacity_opportunity", 0) > 0 else ""
    )
    gap_line = (
        f'<b>${roi["spend_gap_per_guest"]:.2f}</b> avg spend gap per guest '
        f'vs your top-performing event type'
    )

    supporting = " &nbsp;·&nbsp; ".join(
        line for line in [gap_line, promo_line, cap_line] if line
    )

    st.markdown(
        f"""
<div class="roi-card">
  <div class="roi-headline">${roi['opportunity_value']:,}</div>
  <div class="roi-label">identified revenue opportunity</div>
  <div style="font-family:'Jost',sans-serif;font-size:0.82rem;color:#c9a0aa;line-height:1.6;">
    {supporting}
  </div>
</div>
""",
        unsafe_allow_html=True,
    )
