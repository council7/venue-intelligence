"""
app/dashboard.py
----------------
Business owner dashboard for the Venue Intelligence app.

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

from app.components.date_range import render_date_range_selector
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

st.set_page_config(page_title="Venue Intelligence", page_icon="🌹", layout="wide")
inject_theme()

st.title("Urban Rose")
st.markdown(
    "<p style='font-family:Cormorant Garamond,serif; font-size:1rem; "
    "color:#8a6e78; letter-spacing:0.18em; text-transform:uppercase; "
    "margin-top:-0.8rem; margin-bottom:0.4rem;'>Venue Intelligence</p>",
    unsafe_allow_html=True,
)

selected_days = render_date_range_selector()
raw_results = run_event_agent()
results = filter_agent_results(raw_results, selected_days)

tab_overview, tab_schedule, tab_log, tab_marketing, tab_settings = st.tabs(
    [
        "◈ Overview",
        "📅 Schedule",
        "✦ Log Event",
        "✦ Marketing",
        "⚙ Settings",
    ]
)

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
