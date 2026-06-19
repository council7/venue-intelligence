"""Numbered focus list for top recommendations."""

import streamlit as st


def render_focus_list(recommendations: list[str], limit: int = 3) -> None:
    if not recommendations:
        return

    items = recommendations[:limit]
    items_html = "".join(
        f'<div class="focus-item"><span class="focus-num">{i + 1}</span>'
        f'<span>{rec}</span></div>'
        for i, rec in enumerate(items)
    )

    st.markdown(
        f"""
<div class="focus-panel">
  <div class="focus-panel-label">This week's focus</div>
  {items_html}
</div>
""",
        unsafe_allow_html=True,
    )
