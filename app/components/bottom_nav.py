"""Fixed bottom navigation bar (session-state driven)."""

import streamlit as st

NAV_ITEMS = [
    ("overview", "◈", "Overview", False),
    ("schedule", "📅", "Schedule", False),
    ("log", "+", "Log Event", True),
    ("marketing", "✦", "Marketing", False),
    ("settings", "⚙", "Settings", False),
]


def render_bottom_nav(current: str) -> None:
    st.markdown('<div id="vi-bottom-nav-anchor"></div>', unsafe_allow_html=True)
    cols = st.columns([1, 1, 1.35, 1, 1])
    for col, (key, icon, label, is_fab) in zip(cols, NAV_ITEMS):
        with col:
            active = current == key
            display = f"{icon}\n{label}" if not is_fab else f"{icon}  {label}"
            btn_type = "primary" if is_fab else "secondary"
            if st.button(
                display,
                key=f"vi_nav_{key}",
                use_container_width=True,
                type=btn_type,
            ):
                st.session_state["nav_page"] = key
                st.rerun()
            if active and not is_fab:
                st.markdown(
                    f'<div class="vi-nav-active-dot" data-for="{key}"></div>',
                    unsafe_allow_html=True,
                )


def get_nav_page() -> str:
    return st.session_state.setdefault("nav_page", "overview")
