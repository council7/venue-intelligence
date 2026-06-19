"""Global date range selector."""

import streamlit as st

from app.utils.constants import DATE_RANGE_OPTIONS


def render_date_range_selector() -> int | None:
    if "date_range_label" not in st.session_state:
        st.session_state["date_range_label"] = "30d"

    col_spacer, col_selector = st.columns([3, 1])
    with col_selector:
        st.markdown(
            '<div class="date-range-label">Time period</div>',
            unsafe_allow_html=True,
        )
        selected = st.radio(
            "Time period",
            options=list(DATE_RANGE_OPTIONS.keys()),
            index=list(DATE_RANGE_OPTIONS.keys()).index(
                st.session_state["date_range_label"]
            ),
            horizontal=True,
            label_visibility="collapsed",
            key="date_range_selector",
        )
        st.session_state["date_range_label"] = selected

    return DATE_RANGE_OPTIONS[selected]
