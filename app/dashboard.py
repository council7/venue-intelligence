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
from app.components.top_nav import get_nav_page, render_top_nav
from app.styles.theme import inject_theme
from app.tabs.log_event import render_log_event_tab
from app.tabs.marketing import render_marketing_tab
from app.tabs.overview import render_overview_tab
from app.tabs.schedule import render_schedule_tab
from app.tabs.settings import render_settings_tab
from app.utils.auth import require_login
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
require_login()

selected_days = render_header()
page = get_nav_page()
render_top_nav(page)

raw_results = run_event_agent()
results = filter_agent_results(raw_results, selected_days)

if page == "overview":
    render_overview_tab(results)
elif page == "schedule":
    render_schedule_tab(raw_results)
elif page == "log":
    render_log_event_tab()
elif page == "marketing":
    render_marketing_tab(results)
elif page == "settings":
    render_settings_tab()
