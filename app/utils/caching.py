"""Cached agent runs."""

import streamlit as st

from agents.event_intelligence_agent import EventIntelligenceAgent


@st.cache_data(ttl=300)
def run_event_agent() -> dict:
    return EventIntelligenceAgent().run(write_report=True)


def clear_agent_cache() -> None:
    run_event_agent.clear()
