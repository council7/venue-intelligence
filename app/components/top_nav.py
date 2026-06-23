"""Top navigation bar (session-state driven)."""

import streamlit as st

NAV_ITEMS = [
    ("overview", "◈", "Overview", False),
    ("schedule", "📅", "Schedule", False),
    ("log", "+", "Log Event", True),
    ("marketing", "✦", "Marketing", False),
    ("settings", "⚙", "Settings", False),
]


def render_top_nav(current: str) -> None:
    st.markdown('<div id="vi-top-nav-anchor"></div>', unsafe_allow_html=True)
    cols = st.columns([1, 1, 1.35, 1, 1])
    for col, (key, icon, label, is_fab) in zip(cols, NAV_ITEMS):
        with col:
            active = current == key
            st.markdown(
                f'<div class="vi-nav-slot" data-active="{str(active).lower()}" '
                f'data-fab="{str(is_fab).lower()}"></div>',
                unsafe_allow_html=True,
            )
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
                st.markdown('<div class="vi-nav-active-indicator"></div>', unsafe_allow_html=True)


def get_nav_page() -> str:
    return st.session_state.setdefault("nav_page", "overview")
