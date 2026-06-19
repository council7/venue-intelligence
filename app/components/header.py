"""
app/components/header.py
------------------------
Top header row: brand identity (left) + date range dropdown & DB badge (right).

Returns the selected day-window integer (or None for All time) so dashboard.py
can pass it straight into filter_agent_results.
"""

import os

import streamlit as st

from app.utils.constants import DATE_RANGE_OPTIONS


def render_header() -> int | None:
    """Render the branded header row and return the selected date-range days."""

    if "date_range_label" not in st.session_state:
        st.session_state["date_range_label"] = "30d"

    db_label = "Postgres" if os.environ.get("DATABASE_URL") else "local database"

    left_col, right_col = st.columns([3, 1])

    with left_col:
        st.markdown(
            """
<div style="padding: 1rem 0 0.8rem;">
  <div class="vi-brand-name">Urban Rose</div>
  <div class="vi-brand-sub">Venue Intelligence</div>
</div>
""",
            unsafe_allow_html=True,
        )

    with right_col:
        st.markdown(
            f'<div style="padding-top:1.4rem;display:flex;align-items:center;'
            f'justify-content:flex-end;gap:0.6rem;">'
            f'<div class="vi-db-badge">Data: {db_label}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        selected_label = st.selectbox(
            "Time period",
            options=list(DATE_RANGE_OPTIONS.keys()),
            index=list(DATE_RANGE_OPTIONS.keys()).index(
                st.session_state["date_range_label"]
            ),
            key="date_range_selector",
            label_visibility="collapsed",
            format_func=lambda k: f"Last {k}" if k != "All" else "All time",
        )
        st.session_state["date_range_label"] = selected_label

    st.markdown(
        '<hr style="border:none;border-top:1px solid rgba(201,107,126,0.18);'
        'margin:0 0 1.2rem;" />',
        unsafe_allow_html=True,
    )

    return DATE_RANGE_OPTIONS[selected_label]
