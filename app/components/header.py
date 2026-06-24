"""
Top header row: brand identity (left) + date range dropdown & DB badge (right).
"""

import streamlit as st

from app.utils.config import get_secret
from app.utils.constants import DATE_RANGE_OPTIONS


def render_header() -> int | None:
    if "date_range_label" not in st.session_state:
        st.session_state["date_range_label"] = "30d"

    db_label = "Postgres" if get_secret("DATABASE_URL") else "local database"
    options = list(DATE_RANGE_OPTIONS.keys())
    current = st.session_state["date_range_label"]

    left, right = st.columns([2.2, 1])

    with left:
        st.markdown(
            """
<div class="vi-header-brand">
  <div class="vi-brand-name">Urban Rose</div>
  <div class="vi-brand-sub">Venue Intelligence</div>
</div>
""",
            unsafe_allow_html=True,
        )

    with right:
        st.markdown(
            f'<div class="vi-header-controls">'
            f'<span class="vi-db-badge">● Data: {db_label}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
        selected_label = st.selectbox(
            "Time period",
            options=options,
            index=options.index(current),
            key="date_range_selector",
            label_visibility="collapsed",
            format_func=lambda k: f"Last {k}" if k != "All" else "All time",
        )
        st.session_state["date_range_label"] = selected_label

    st.markdown('<div class="vi-header-rule"></div>', unsafe_allow_html=True)
    return DATE_RANGE_OPTIONS[selected_label]
