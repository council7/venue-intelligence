"""
app/components/nav_bar.py
-------------------------
Bottom navigation bar implementation notes.

APPROACH USED
─────────────
Streamlit's st.tabs() is kept as the navigation primitive because it provides
reliable Python-level tab switching without custom components.  The bottom-nav
appearance is achieved entirely via CSS injected in theme.py:

  • [data-baseweb="tab-list"]  → position:fixed; bottom:0
  • [data-baseweb="tab"]        → nav-item styling
  • :nth-child(3)               → Log Event center FAB

WHAT CANNOT BE REPLICATED IN STREAMLIT (and workarounds)
─────────────────────────────────────────────────────────
1. True HTML <button> inside st.markdown triggering Python state
   → Workaround: styled st.tabs() with CSS repositioning (used here)

2. Native mobile safe-area padding (iPhone home bar)
   → Workaround: env(safe-area-inset-bottom, 0px) in CSS padding

3. Tab icon above label (icon + text stacked)
   → Workaround: Unicode glyphs prefixed to tab labels in st.tabs()

4. Active indicator dot/pip below icon
   → Workaround: border-top on [aria-selected=true] tab

5. Ripple / press animation on tap
   → Not possible without a custom Streamlit component

SESSION-STATE NAVIGATION PATTERN (alternative, not used here)
──────────────────────────────────────────────────────────────
If you need to drive navigation from anywhere in the app (e.g., a CTA
button deep in a tab that jumps to another tab), use this pattern:

    # In any component:
    if st.button("Go to Log Event"):
        st.session_state["active_tab"] = "log"
        st.rerun()

    # In dashboard.py, map active_tab to a tab index:
    TAB_ORDER = ["overview", "schedule", "log", "marketing", "settings"]
    default_idx = TAB_ORDER.index(st.session_state.get("active_tab", "overview"))

    # Unfortunately Streamlit tabs cannot be programmatically switched
    # without resorting to a JS postMessage hack or st.experimental_rerun
    # with query_params.  The CSS-repositioned tab approach is simpler.
"""


# Icons embedded in tab labels (used by dashboard.py)
NAV_LABELS = [
    "◈  Overview",
    "📅  Schedule",
    "+  Log Event",
    "✦  Marketing",
    "⚙  Settings",
]
