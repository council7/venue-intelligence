"""Wrap Plotly charts in a styled card matching the mockup."""

import streamlit as st


def chart_card_open(title: str) -> None:
    st.markdown(
        f'<div class="chart-card"><div class="chart-card-title">{title}</div>',
        unsafe_allow_html=True,
    )


def chart_card_close() -> None:
    st.markdown("</div>", unsafe_allow_html=True)
