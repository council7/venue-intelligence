"""
app/dashboard.py
----------------
Urban Rose — Venue Intelligence dashboard entry point.

RUN WITH:
    streamlit run app/dashboard.py
"""

import logging
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from app.components.header import render_header
from app.components.nav_bar import NAV_LABELS
from app.styles.theme import inject_theme
from app.tabs.log_event import render_log_event_tab
from app.tabs.marketing import render_marketing_tab
from app.tabs.overview import render_overview_tab
from app.tabs.schedule import render_schedule_tab
from app.tabs.settings import render_settings_tab
from app.utils.caching import run_event_agent
from app.utils.date_filter import filter_agent_results
from app.utils.secrets import load_secrets_to_env

load_secrets_to_env()

logging.basicConfig(level=logging.INFO)
_db_backend = "Postgres" if os.environ.get("DATABASE_URL") else "SQLite"
logging.info(f"[venue-intelligence] Database backend: {_db_backend}")

st.set_page_config(
    page_title="Urban Rose — Venue Intelligence",
    page_icon="🌹",
    layout="wide",
    initial_sidebar_state="collapsed",
)
inject_theme()

# Header row renders brand identity + returns selected date window
selected_days = render_header()

raw_results = run_event_agent()
results = filter_agent_results(raw_results, selected_days)

# Bottom nav bar — CSS in theme.py repositions this tab list to fixed-bottom
tab_overview, tab_schedule, tab_log, tab_marketing, tab_settings = st.tabs(NAV_LABELS)

with tab_overview:
    render_overview_tab(results)

with tab_schedule:
    render_schedule_tab(raw_results)

with tab_log:
    render_log_event_tab()

with tab_marketing:
    render_marketing_tab(results)

with tab_settings:
    render_settings_tab()
