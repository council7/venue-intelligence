"""
app/components/date_range.py
-----------------------------
Standalone date-range selector (selectbox variant).
Used when the header component is not available.
For the main dashboard, prefer app.components.header.render_header()
which embeds the selector inline in the header row.
"""

import streamlit as st

from app.utils.constants import DATE_RANGE_OPTIONS


def render_date_range_selector() -> int | None:
    """Render a compact date-range selectbox and return the day count."""

    if "date_range_label" not in st.session_state:
        st.session_state["date_range_label"] = "30d"

    _, col_selector = st.columns([3, 1])
    with col_selector:
        selected = st.selectbox(
            "Time period",
            options=list(DATE_RANGE_OPTIONS.keys()),
            index=list(DATE_RANGE_OPTIONS.keys()).index(
                st.session_state["date_range_label"]
            ),
            key="date_range_selector",
            label_visibility="collapsed",
            format_func=lambda k: f"Last {k}" if k != "All" else "All time",
        )
        st.session_state["date_range_label"] = selected

    return DATE_RANGE_OPTIONS[selected]
