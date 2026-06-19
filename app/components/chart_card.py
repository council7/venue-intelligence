"""Chart section wrapper — title + bordered container (no split HTML divs)."""

import streamlit as st


def render_chart_section(title: str, render_chart) -> None:
    """Render a chart with a styled title; uses native container border."""
    st.markdown(
        f'<div class="chart-card-title">{title}</div>',
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        render_chart()
