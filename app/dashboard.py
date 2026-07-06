"""
app/dashboard.py
----------------
Business owner dashboard for the Venue Intelligence app.

RUN WITH:
    streamlit run app/dashboard.py
"""

import hmac
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

# Make project-root imports work regardless of which directory Streamlit runs from.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from agents.event_intelligence_agent import EventIntelligenceAgent
from agents.daily_brief_agent import DailyBriefAgent
from agents.customer_flow_agent import CustomerFlowAgent
from agents.marketing_agent import MarketingAgent
from agents.daily_report_agent import DailyReportAgent
from agents.booking_optimizer_agent import BookingOptimizerAgent, _upcoming_mondays
from common import pf_html, pf_badge_html, PF_LEGEND
from database.db import (
    insert_event,
    load_daily_reports,
    load_latest_daily_report,
    load_optimizer_weeks,
    get_setting,
    set_setting,
)


# ---------------------------------------------------------------------------
# Load Streamlit secrets into env vars (only matters when deployed).
# db.py reads env vars so it stays clean of any Streamlit imports.
# ---------------------------------------------------------------------------
def _load_secrets_to_env() -> None:
    try:
        if "spreadsheet_id" in st.secrets:
            os.environ.setdefault("SPREADSHEET_ID", st.secrets["spreadsheet_id"])
        if "gcp_service_account" in st.secrets:
            os.environ.setdefault(
                "GOOGLE_SERVICE_ACCOUNT_JSON",
                json.dumps(dict(st.secrets["gcp_service_account"])),
            )
        if "anthropic_api_key" in st.secrets:
            os.environ.setdefault("ANTHROPIC_API_KEY", st.secrets["anthropic_api_key"])
        if "database_url" in st.secrets:
            os.environ.setdefault("DATABASE_URL", st.secrets["database_url"])
    except Exception:
        pass


_load_secrets_to_env()

import logging
logging.basicConfig(level=logging.INFO)
_db_backend = "Postgres" if os.environ.get("DATABASE_URL") else "SQLite"
logging.info(f"[venue-intelligence] Database backend: {_db_backend}")


def _require_login() -> None:
    """Shared-password gate when app_password is set in Streamlit secrets."""
    try:
        if "app_password" not in st.secrets:
            return
        expected = str(st.secrets["app_password"])
    except Exception:
        return

    if st.session_state.get("authenticated"):
        return

    st.title("Venue Intelligence")
    st.caption("Enter the venue password to continue.")
    password = st.text_input("Password", type="password", key="login_password")
    if st.button("Sign in", type="primary"):
        if hmac.compare_digest(password, expected):
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    st.stop()


# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Venue Intelligence", page_icon="🌹", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,600;1,300;1,400&family=Jost:wght@300;400;500&display=swap');

/* ── Base ─────────────────────────────────────────────────── */
html, body, .stApp {
    background: #0f0b12;
}

/* Sidebar / secondary backgrounds pick up secondaryBackgroundColor,
   but reinforce here for form containers and tab panels */
section[data-testid="stSidebar"],
div[data-testid="stForm"],
div[data-testid="stVerticalBlock"] > div[data-testid="stHorizontalBlock"] {
    background: transparent;
}

/* ── Typography ───────────────────────────────────────────── */
h1, h2, h3, h4 {
    font-family: 'Cormorant Garamond', Georgia, serif !important;
    letter-spacing: 0.04em;
    font-weight: 400;
}

p, label, div, span, td, th, .stMarkdown {
    font-family: 'Jost', sans-serif !important;
    font-weight: 300;
}

/* ── Title ────────────────────────────────────────────────── */
h1 {
    font-size: 2.6rem !important;
    font-weight: 300 !important;
    background: linear-gradient(100deg, #f0c4cc 0%, #c96b7e 45%, #7d3a54 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    padding-bottom: 0.15rem;
}

/* Decorative rule under the title */
h1::after {
    content: "";
    display: block;
    margin-top: 0.4rem;
    height: 1px;
    background: linear-gradient(90deg, #c96b7e44, #c96b7e, #c96b7e44);
}

/* ── Tabs ─────────────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    border-bottom: 1px solid rgba(201, 107, 126, 0.25);
    gap: 0.5rem;
}

.stTabs [data-baseweb="tab"] {
    font-family: 'Jost', sans-serif !important;
    font-size: 0.72rem !important;
    font-weight: 500 !important;
    letter-spacing: 0.14em !important;
    text-transform: uppercase;
    color: #b8a0aa !important;
    padding: 0.5rem 1rem !important;
    border-radius: 0 !important;
    background: transparent !important;
    border-bottom: 2px solid transparent !important;
    transition: color 0.2s, border-color 0.2s;
}

.stTabs [aria-selected="true"] {
    color: #e8a0b0 !important;
    border-bottom: 2px solid #c96b7e !important;
    background: transparent !important;
}

/* ── Metric cards ─────────────────────────────────────────── */
[data-testid="stMetric"] {
    background: rgba(201, 107, 126, 0.07);
    border: 1px solid rgba(201, 107, 126, 0.22);
    border-radius: 10px;
    padding: 1rem 1.1rem !important;
}

[data-testid="stMetricLabel"] p {
    font-size: 0.7rem !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase;
    color: #b8a0aa !important;
}

[data-testid="stMetricValue"] {
    font-family: 'Cormorant Garamond', serif !important;
    font-size: 1.9rem !important;
    font-weight: 400 !important;
    color: #f0d8de !important;
}

[data-testid="stMetricDelta"] svg { display: none; }
[data-testid="stMetricDelta"] > div {
    font-size: 0.72rem !important;
    letter-spacing: 0.06em;
}

/* ── Buttons ──────────────────────────────────────────────── */
.stButton > button[kind="primary"],
button[kind="primary"] {
    background: linear-gradient(135deg, #7d3a54 0%, #c96b7e 100%) !important;
    border: none !important;
    border-radius: 6px !important;
    font-family: 'Jost', sans-serif !important;
    font-size: 0.78rem !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase;
    color: #fce8ed !important;
    padding: 0.45rem 1.4rem !important;
    transition: opacity 0.2s;
}

.stButton > button[kind="primary"]:hover { opacity: 0.85 !important; }

/* ── Success / Warning callouts ───────────────────────────── */
div[data-testid="stAlert"] {
    border-radius: 8px;
    border-left-width: 3px !important;
}

/* ── Dividers ─────────────────────────────────────────────── */
hr {
    border-color: rgba(201, 107, 126, 0.18) !important;
}

/* ── Subheaders ───────────────────────────────────────────── */
h2 {
    font-size: 1.35rem !important;
    color: #e8c0ca !important;
    margin-top: 1.4rem !important;
}

/* ── Caption / small text ─────────────────────────────────── */
small, .stCaption, [data-testid="stCaptionContainer"] p {
    color: #8a6e78 !important;
    font-size: 0.72rem !important;
    letter-spacing: 0.06em;
}

/* ── ROI card ──────────────────────────────────────────────── */
.roi-card {
    background: linear-gradient(135deg, rgba(125,58,84,0.18) 0%, rgba(201,107,126,0.10) 100%);
    border: 1px solid rgba(201,107,126,0.35);
    border-radius: 12px;
    padding: 1.4rem 1.8rem 1.2rem;
    margin: 1.2rem 0 0.4rem;
}
.roi-headline {
    font-family: 'Cormorant Garamond', serif;
    font-size: 3rem;
    font-weight: 300;
    color: #f0d8de;
    line-height: 1;
    margin: 0 0 0.15rem;
}
.roi-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.7rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #b8a0aa;
    margin-bottom: 1.1rem;
}
.roi-divider {
    border: none;
    border-top: 1px solid rgba(201,107,126,0.2);
    margin: 1rem 0 0.8rem;
}
.roi-insight-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.68rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #9b6e7a;
    margin-bottom: 0.5rem;
}
.roi-insight-item {
    font-family: 'Jost', sans-serif;
    font-size: 0.88rem;
    color: #e0ccd2;
    line-height: 1.55;
    padding: 0.3rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.08);
}

/* ── Recap / Next-night cards ──────────────────────────────── */
.brief-card {
    background: linear-gradient(135deg, rgba(125,58,84,0.16) 0%, rgba(201,107,126,0.08) 100%);
    border: 1px solid rgba(201,107,126,0.30);
    border-radius: 12px;
    padding: 1.2rem 1.6rem;
    margin: 0.6rem 0 1rem;
}
.brief-eyebrow {
    font-family: 'Jost', sans-serif;
    font-size: 0.66rem;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #9b6e7a;
    margin-bottom: 0.35rem;
}
.brief-title {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.7rem;
    font-weight: 400;
    color: #f0d8de;
    line-height: 1.1;
    margin-bottom: 0.1rem;
}
.brief-sub {
    font-family: 'Jost', sans-serif;
    font-size: 0.78rem;
    color: #b8a0aa;
    margin-bottom: 0.9rem;
}
.brief-stats {
    display: flex;
    flex-wrap: wrap;
    gap: 1.6rem;
    margin: 0.6rem 0 0.9rem;
}
.brief-stat-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.62rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #9b7a84;
}
.brief-stat-value {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.45rem;
    color: #f0d8de;
}
.brief-delta-pos { color: #7ec99a; font-size: 0.78rem; font-family:'Jost',sans-serif; }
.brief-delta-neg { color: #c97a7a; font-size: 0.78rem; font-family:'Jost',sans-serif; }
.brief-insight {
    font-family: 'Jost', sans-serif;
    font-size: 0.9rem;
    color: #e0ccd2;
    line-height: 1.55;
    border-top: 1px solid rgba(201,107,126,0.15);
    padding-top: 0.7rem;
    margin-top: 0.3rem;
}
.brief-insight-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.62rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #9b6e7a;
    margin-bottom: 0.3rem;
}
.pf-legend {
    font-family: 'Jost', sans-serif;
    font-size: 0.64rem;
    color: #7a5a64;
    letter-spacing: 0.06em;
    margin-top: 0.4rem;
}

/* ── Forecast widget ───────────────────────────────────────── */
.forecast-row {
    display: flex;
    align-items: center;
    padding: 0.55rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.10);
    gap: 0.5rem;
}
.forecast-row:last-child { border-bottom: none; }
.forecast-type {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.05rem;
    font-weight: 400;
    color: #e8c0ca;
    min-width: 160px;
}
.forecast-revenue {
    font-family: 'Jost', sans-serif;
    font-size: 0.92rem;
    color: #f0d8de;
    font-weight: 500;
    min-width: 145px;
}
.forecast-sub {
    font-family: 'Jost', sans-serif;
    font-size: 0.78rem;
    color: #9b7a84;
    flex: 1;
}
.forecast-trend-up     { color: #7ec99a; font-size: 0.78rem; min-width: 90px; }
.forecast-trend-down   { color: #c97a7a; font-size: 0.78rem; min-width: 90px; }
.forecast-trend-stable { color: #9b8a7a; font-size: 0.78rem; min-width: 90px; }
.forecast-pts {
    font-family: 'Jost', sans-serif;
    font-size: 0.68rem;
    letter-spacing: 0.08em;
    color: #6a5060;
    text-align: right;
    min-width: 70px;
}

/* ── Optimizer tab ─────────────────────────────────────────── */
@keyframes roseGlow {
    from { box-shadow: 0 0 6px rgba(201,107,126,0.15), 0 0 14px rgba(201,107,126,0.07); }
    to   { box-shadow: 0 0 20px rgba(201,107,126,0.45), 0 0 36px rgba(201,107,126,0.18); }
}
.opt-week-new {
    border: 1px solid rgba(201,107,126,0.55);
    border-radius: 10px;
    padding: 1rem 1.4rem 0.8rem;
    margin-bottom: 1.2rem;
    animation: roseGlow 2.6s ease-in-out infinite alternate;
}
.opt-week-retained {
    border: 1px solid rgba(201,107,126,0.14);
    border-radius: 10px;
    padding: 1rem 1.4rem 0.8rem;
    margin-bottom: 1.2rem;
}
.opt-week-header {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.15rem;
    font-weight: 400;
    color: #e8c0ca;
    margin-bottom: 0.7rem;
    display: flex;
    align-items: center;
    gap: 0.6rem;
}
.opt-new-badge {
    font-family: 'Jost', sans-serif;
    font-size: 0.6rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #c96b7e;
    border: 1px solid rgba(201,107,126,0.5);
    border-radius: 4px;
    padding: 0.1rem 0.4rem;
}
.opt-event-row {
    display: flex;
    align-items: baseline;
    gap: 0.8rem;
    padding: 0.38rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.07);
}
.opt-event-row:last-child { border-bottom: none; }
.opt-event-date {
    font-family: 'Jost', sans-serif;
    font-size: 0.72rem;
    color: #7a5a64;
    min-width: 90px;
}
.opt-event-name {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1rem;
    color: #ede0e5;
    min-width: 180px;
}
.opt-event-rev {
    font-family: 'Jost', sans-serif;
    font-size: 0.82rem;
    color: #c9a0aa;
    min-width: 80px;
}
.opt-event-factor {
    font-family: 'Jost', sans-serif;
    font-size: 0.75rem;
    color: #7a5a64;
    font-style: italic;
    flex: 1;
}
.opt-prev-row {
    display: flex;
    align-items: baseline;
    gap: 0.8rem;
    padding: 0.38rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.07);
}
.opt-prev-row:last-child { border-bottom: none; }
.opt-actual-badge-pos {
    font-family: 'Jost', sans-serif;
    font-size: 0.72rem;
    color: #7ec99a;
    min-width: 70px;
}
.opt-actual-badge-neg {
    font-family: 'Jost', sans-serif;
    font-size: 0.72rem;
    color: #c97a7a;
    min-width: 70px;
}

/* ── Optimizer calendar view ───────────────────────────────── */
.cal-weekday-row, .cal-grid {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 6px;
}
.cal-weekday-row { margin: 0.2rem 0 0.5rem; }
.cal-weekday {
    font-family: 'Jost', sans-serif;
    font-size: 0.6rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #8a6e78;
    text-align: center;
    padding-bottom: 0.2rem;
}
.cal-grid { margin-top: 0.5rem; }
.cal-cell {
    min-height: 84px;
    border: 1px solid rgba(201,107,126,0.10);
    border-radius: 8px;
    padding: 5px 6px;
    background: rgba(201,107,126,0.025);
    position: relative;
}
.cal-cell-empty { background: transparent; border-style: dashed; border-color: rgba(201,107,126,0.07); }
.cal-daynum {
    font-family: 'Jost', sans-serif;
    font-size: 0.6rem;
    color: #7a5a64;
}
.cal-event {
    margin-top: 5px;
    border-radius: 6px;
    padding: 5px 7px;
    background: linear-gradient(135deg, rgba(125,58,84,0.30) 0%, rgba(201,107,126,0.16) 100%);
    border: 1px solid rgba(201,107,126,0.30);
    position: relative;
    cursor: help;
}
.cal-event:hover { border-color: rgba(201,107,126,0.7); }
.cal-ev-name {
    font-family: 'Cormorant Garamond', serif;
    font-size: 0.85rem;
    color: #f0d8de;
    line-height: 1.1;
}
.cal-ev-rev {
    font-family: 'Jost', sans-serif;
    font-size: 0.66rem;
    color: #c9a0aa;
    margin-top: 1px;
}
.cal-ev-actual-pos { font-family:'Jost',sans-serif; font-size:0.62rem; color:#7ec99a; margin-top:2px; }
.cal-ev-actual-neg { font-family:'Jost',sans-serif; font-size:0.62rem; color:#c97a7a; margin-top:2px; }
.cal-exp {
    font-family: 'Jost', sans-serif;
    font-size: 0.56rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #d2a0b0;
    margin-top: 2px;
}
/* Hover tooltip */
.cal-tip {
    display: none;
    position: absolute;
    z-index: 60;
    left: 0;
    top: calc(100% + 5px);
    width: 220px;
    background: #1a1016;
    border: 1px solid rgba(201,107,126,0.55);
    border-radius: 9px;
    padding: 0.7rem 0.8rem;
    box-shadow: 0 10px 30px rgba(0,0,0,0.55);
}
.cal-event:hover .cal-tip { display: block; }
.cal-tip-title {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.05rem;
    color: #f0d8de;
    margin-bottom: 0.1rem;
}
.cal-tip-date {
    font-family: 'Jost', sans-serif;
    font-size: 0.66rem;
    color: #9b7a84;
    margin-bottom: 0.5rem;
}
.cal-tip-row {
    font-family: 'Jost', sans-serif;
    font-size: 0.74rem;
    color: #e0ccd2;
    line-height: 1.5;
    padding: 0.15rem 0;
}
.cal-tip-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.58rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #9b6e7a;
    margin-top: 0.4rem;
}
</style>
""", unsafe_allow_html=True)

_require_login()

st.title("Urban Rose")
st.markdown(
    "<p style='font-family:Cormorant Garamond,serif; font-size:1rem; "
    "color:#8a6e78; letter-spacing:0.18em; text-transform:uppercase; "
    "margin-top:-0.8rem; margin-bottom:1.2rem;'>Venue Intelligence</p>",
    unsafe_allow_html=True,
)

_data_source = "Google Sheets" if os.environ.get("SPREADSHEET_ID") else "local database"
st.caption(f"Data source: {_data_source}")

# ---------------------------------------------------------------------------
# Cached agent run — ttl=300 auto-refreshes every 5 minutes.
# Call run_event_agent.clear() after a form submit to force an immediate refresh.
#
# Metric computation (EventIntelligenceAgent) is cheap and refreshes whenever a
# new event is logged. The AI prose is routed through DailyBriefAgent, which is
# itself persisted per venue-day (3am-ET reset) — so clearing this 5-minute
# cache re-reads the metrics but reuses the stored brief, keeping Claude usage
# to one call per venue-day.
# ---------------------------------------------------------------------------
@st.cache_data(ttl=300)
def run_event_agent() -> dict:
    context = EventIntelligenceAgent().run(write_report=True, generate_ai=False)
    return DailyBriefAgent().run(context=context)


def _optimizer_next_night(today) -> dict | None:
    """
    Fallback for the 'next night' section when nothing is in scheduled_events:
    the earliest upcoming event from the Booking Optimizer's *cached* schedule.
    Reads stored schedules only — never triggers a new Opus call from this tab.
    """
    cached = load_optimizer_weeks([str(w) for w in _upcoming_mondays()])
    cands = [
        ev
        for sched in cached.values()
        for ev in sched.get("events", [])
        if ev.get("date", "") >= today.isoformat()
    ]
    cands.sort(key=lambda e: e["date"])
    return cands[0] if cands else None


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_events, tab_log, tab_flow, tab_marketing, tab_report, tab_optimizer = st.tabs(
    ["🌹 Event Intelligence", "✦ Log Event", "◈ Customer Flow", "✦ Marketing", "◈ Daily Report", "📅 Optimizer"]
)

# ── Event Intelligence ──────────────────────────────────────────────────────
with tab_events:
    results = run_event_agent()
    metrics = results["metrics"]

    # ⚠ TESTING PHASE — remove this block before final deployment ⚠
    # Checks for synthetic test events inserted by the seed scripts:
    #   [TEST] → data/test_phase_seed.py      ([TEST] --purge)
    #   [TT]   → data/tt_phase_seed.py        (4-month trend/forecast dataset)
    # Run each script's --purge to remove its rows before final deployment.
    if not metrics.empty:
        _test_prefixes = {"[TEST]": "test_phase_seed", "[TT]": "tt_phase_seed"}
        _present = {
            p: int(metrics["event_name"].str.startswith(p).sum())
            for p in _test_prefixes
            if metrics["event_name"].str.startswith(p).any()
        }
        if _present:
            _total = sum(_present.values())
            _purge_cmds = " ".join(
                f"`python data/{_test_prefixes[p]}.py --purge`" for p in _present
            )
            _breakdown = ", ".join(f"{n} {p}" for p, n in _present.items())
            st.warning(
                f"**Testing phase active** — {_total} synthetic test event(s) "
                f"({_breakdown}) are included in this data. Run {_purge_cmds} and "
                "remove this banner before final deployment.",
                icon="⚠️",
            )

    if metrics.empty:
        st.info("No events logged yet. Use the **Log Event** tab to add your first event.")
    else:
        summary = results["summary"]
        trends = results.get("trends", {})
        period = trends.get("period_label", "This month")

        TYPE_DISPLAY = {
            "dj": "DJ Night", "live_music": "Live Music", "trivia": "Trivia Night",
            "comedy": "Comedy Night", "tasting": "Wine / Spirits Tasting",
            "open_mic": "Open Mic", "other": "Other",
        }

        def _fmt_delta(pct):
            return f"{pct:+.1f}%" if pct is not None else None

        def _delta_span(pct, suffix):
            if pct is None:
                return ""
            cls = "brief-delta-pos" if pct >= 0 else "brief-delta-neg"
            return f'<span class="{cls}">{pct:+.1f}% {suffix}</span>'

        _show_pf_legend = False  # set True whenever a PF badge is rendered

        # ── Last-night recap (featured first) ────────────────────────────
        recap = results.get("recap")
        if recap:
            _show_pf_legend = True
            when = (
                "Last night" if recap["is_last_night"]
                else f"Most recent event night · {recap['nights_ago']} days ago"
            )
            rtype = TYPE_DISPLAY.get(recap["event_type"], recap["event_type"].replace("_", " ").title())
            perf_bits = " &nbsp;·&nbsp; ".join(
                b for b in [
                    _delta_span(recap.get("trend_vs_type_pct"), f"vs {rtype} avg"),
                    _delta_span(recap.get("forecast_error_pct"), "vs forecast"),
                ] if b
            )
            recap_insight = results.get("recap_insight")
            insight_html = (
                f'<div class="brief-insight"><div class="brief-insight-label">AI insight</div>{recap_insight}</div>'
                if recap_insight else ""
            )
            # Weather annotation (Stage 1: descriptive only, never a metric).
            # Best-effort — omit silently if the weather fetch returned nothing.
            _wx = recap.get("weather")
            weather_html = ""
            if _wx:
                _rain = (
                    f" · {_wx['precip_mm']:.0f}mm rain"
                    if _wx.get("precip_mm", 0) and _wx["precip_mm"] >= 1 else ""
                )
                weather_html = (
                    '<div style="font-family:\'Jost\',sans-serif;font-size:0.78rem;'
                    'color:#9b7a84;margin-top:0.15rem;">'
                    f"Evening weather: {_wx['condition']} · "
                    f"{_wx['temp_f']:.0f}°F{_rain}</div>"
                )
            st.markdown(f"""
<div class="brief-card">
  <div class="brief-eyebrow">{when}</div>
  <div class="brief-title">{recap['event_name']}</div>
  <div class="brief-sub">{recap['date']} · {recap['day_of_week']} · {rtype}</div>
  {weather_html}
  <div class="brief-stats">
    <div><div class="brief-stat-label">Revenue</div><div class="brief-stat-value">${recap['total_sales']:,}</div></div>
    <div><div class="brief-stat-label">Guests</div><div class="brief-stat-value">{recap['attendance']:,}</div></div>
    <div><div class="brief-stat-label">Avg spend</div><div class="brief-stat-value">${recap['avg_spend_per_guest']:.2f}</div></div>
    <div><div class="brief-stat-label">Occupancy</div><div class="brief-stat-value">{recap['occupancy_pct']:.0f}%</div></div>
    <div><div class="brief-stat-label">Peak time</div><div class="brief-stat-value">{pf_badge_html()}</div></div>
  </div>
  <div style="font-family:'Jost',sans-serif;font-size:0.82rem;color:#c9a0aa;">{perf_bits}</div>
  {insight_html}
</div>
""", unsafe_allow_html=True)

        # ── Next applicable night ────────────────────────────────────────
        _ns = results.get("next_scheduled", {}) or {}
        _next = _ns.get("next_night")
        _next_src = "scheduled"
        if not _next:
            _fallback = _optimizer_next_night(date.today())
            if _fallback:
                _next = {
                    "date":              _fallback["date"],
                    "day_of_week":       _fallback.get("day_of_week", ""),
                    "event_type":        _fallback["event_type"],
                    "event_name":        _fallback.get("display_name")
                                         or TYPE_DISPLAY.get(_fallback["event_type"], _fallback["event_type"]),
                    "target_revenue":    _fallback.get("projected_revenue"),
                    "target_attendance": None,
                    "target_avg_spend":  None,
                }
                _next_src = "optimizer"

        if _next:
            _show_pf_legend = True
            ntype = TYPE_DISPLAY.get(_next["event_type"], _next["event_type"].replace("_", " ").title())
            src_note = (
                "Scheduled" if _next_src == "scheduled"
                else "Optimizer suggestion (none scheduled yet)"
            )
            tr = _next.get("target_revenue")
            ta = _next.get("target_attendance")
            ts = _next.get("target_avg_spend")
            targets = "".join([
                f'<div><div class="brief-stat-label">Target revenue</div><div class="brief-stat-value">${tr:,}</div></div>' if tr else "",
                f'<div><div class="brief-stat-label">Target guests</div><div class="brief-stat-value">~{ta}</div></div>' if ta else "",
                f'<div><div class="brief-stat-label">Target spend</div><div class="brief-stat-value">${ts:.2f}</div></div>' if ts else "",
                f'<div><div class="brief-stat-label">Peak time</div><div class="brief-stat-value">{pf_badge_html()}</div></div>',
            ])
            next_insight = results.get("next_insight")
            n_insight_html = (
                f'<div class="brief-insight"><div class="brief-insight-label">AI suggestion</div>{next_insight}</div>'
                if next_insight else ""
            )
            st.markdown(f"""
<div class="brief-card">
  <div class="brief-eyebrow">Up next · {src_note}</div>
  <div class="brief-title">{_next['event_name']}</div>
  <div class="brief-sub">{_next['date']} · {_next['day_of_week']} · {ntype} &nbsp;·&nbsp; targets shown as goals</div>
  <div class="brief-stats">{targets}</div>
  {n_insight_html}
</div>
""", unsafe_allow_html=True)
        else:
            st.info(
                "No upcoming events scheduled. Add them via **Log Event** "
                "(scheduling upload is a planned feature), or open the **Optimizer** "
                "tab for AI-suggested nights."
            )

        # ── This month vs prior month ────────────────────────────────────
        st.subheader(f"This month · {period}")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Events",
            trends.get("current_event_count", summary["event_count"]),
            delta=f"{trends.get('current_event_count', 0) - trends.get('prior_event_count', 0):+d} vs prior month"
            if trends.get("prior_event_count") else None,
        )
        c2.metric(
            "Attendance",
            f"{trends.get('current_attendance', summary['total_attendance']):,}",
            delta=_fmt_delta(trends.get("attendance_delta_pct")),
        )
        c3.metric(
            "Revenue",
            f"${trends.get('current_revenue', summary['total_sales']):,.0f}",
            delta=_fmt_delta(trends.get("revenue_delta_pct")),
        )
        c4.metric(
            "Avg spend / guest",
            f"${trends.get('current_avg_spend', summary['avg_spend_per_guest']):.2f}",
            delta=_fmt_delta(trends.get("avg_spend_delta_pct")),
        )
        st.caption(f"Compared against the same dates last month ({trends.get('prior_period_label', '')}).")

        c5, c6 = st.columns(2)
        c5.success(
            f"**Best:** {summary['best_event_name']} "
            f"(${summary['best_event_sales']:,.0f})"
        )
        c6.warning(
            f"**Weakest:** {summary['weakest_event_name']} "
            f"(${summary['weakest_event_sales']:,.0f})"
        )

        # ── ROI Opportunity Card ─────────────────────────────────────────
        roi = results.get("roi", {})
        if roi and roi.get("opportunity_value", 0) > 0:
            recs = results["recommendations"]
            insights_html = "".join(
                f'<div class="roi-insight-item">◦ &nbsp;{rec}</div>'
                for rec in recs[:3]
            )

            promo_line = (
                f'<b>${roi["promo_roi"]:.1f}</b> returned per $1 of marketing spend'
                if roi.get("promo_roi") else ""
            )
            cap_line = (
                f'<b>${roi["capacity_opportunity"]:,.0f}</b> available by filling '
                f'{roi["underperforming_count"]} underperforming night(s) to 80% capacity'
                if roi.get("capacity_opportunity", 0) > 0 else ""
            )
            gap_line = (
                f'<b>${roi["spend_gap_per_guest"]:.2f}</b> avg spend gap per guest '
                f'vs your top-performing event type'
            )

            supporting = " &nbsp;·&nbsp; ".join(
                line for line in [gap_line, promo_line, cap_line] if line
            )

            st.markdown(f"""
<div class="roi-card">
  <div class="roi-headline">${roi['opportunity_value']:,}</div>
  <div class="roi-label">identified revenue opportunity</div>
  <div style="font-family:'Jost',sans-serif;font-size:0.82rem;color:#c9a0aa;line-height:1.6;">
    {supporting}
  </div>
  <hr class="roi-divider"/>
  <div class="roi-insight-label">AI Insights</div>
  {insights_html}
</div>
""", unsafe_allow_html=True)

        # ── This week's scheduled events ─────────────────────────────────
        st.subheader("This week's schedule")
        _week = list(_ns.get("week_scheduled") or [])
        _week_src = "scheduled"
        if not _week:
            _today = date.today()
            _week_end = _today + timedelta(days=(6 - _today.weekday()))
            _cached = load_optimizer_weeks([str(w) for w in _upcoming_mondays()])
            _week = sorted(
                (
                    {
                        "date":              ev["date"],
                        "day_of_week":       ev.get("day_of_week", ""),
                        "event_type":        ev["event_type"],
                        "event_name":        ev.get("display_name")
                                             or TYPE_DISPLAY.get(ev["event_type"], ev["event_type"]),
                        "target_revenue":    ev.get("projected_revenue"),
                        "target_attendance": None,
                        "target_avg_spend":  None,
                    }
                    for sched in _cached.values()
                    for ev in sched.get("events", [])
                    if _today.isoformat() <= ev.get("date", "") <= _week_end.isoformat()
                ),
                key=lambda e: e["date"],
            )
            _week_src = "optimizer" if _week else "none"

        if _week:
            st.caption(
                "Scheduled events you've logged."
                if _week_src == "scheduled"
                else "No events scheduled yet — showing Optimizer suggestions."
            )
            _rows_html = ""
            for e in _week:
                _lbl = TYPE_DISPLAY.get(e["event_type"], e["event_type"].replace("_", " ").title())
                _tr = f"${e['target_revenue']:,}" if e.get("target_revenue") else "—"
                _ta = f"~{e['target_attendance']} guests" if e.get("target_attendance") else ""
                _ts = f" &nbsp;·&nbsp; ${e['target_avg_spend']:.2f}/guest" if e.get("target_avg_spend") else ""
                _rows_html += f"""
<div class="forecast-row">
  <span class="opt-event-date">{e['date']} {e.get('day_of_week','')[:3]}</span>
  <span class="forecast-type">{_lbl}</span>
  <span class="forecast-revenue">{_tr} <span style="color:#6a5060;font-size:0.72rem;">target</span></span>
  <span class="forecast-sub">{_ta}{_ts}</span>
</div>"""
            st.markdown(f'<div style="margin:0.5rem 0 1.2rem;">{_rows_html}</div>', unsafe_allow_html=True)
        else:
            st.caption("No events scheduled this week. Add them via Log Event, or see the Optimizer tab.")

        # ── Per-format projections (secondary) ───────────────────────────
        forecasts = results.get("forecasts", [])
        if forecasts:
            with st.expander("Per-format projections (historical averages)"):
                _TREND_LABEL = {"up": "↑ trending up", "down": "↓ trending down", "stable": "→ stable"}
                _TREND_CLASS = {"up": "forecast-trend-up", "down": "forecast-trend-down", "stable": "forecast-trend-stable"}
                rows_html = ""
                for f in forecasts:
                    label     = TYPE_DISPLAY.get(f["event_type"], f["event_type"].replace("_", " ").title())
                    trend_cls = _TREND_CLASS[f["trend"]]
                    trend_lbl = _TREND_LABEL[f["trend"]]
                    pts_label = f"{f['data_points']} event{'s' if f['data_points'] != 1 else ''}"
                    rows_html += f"""
<div class="forecast-row">
  <span class="forecast-type">{label}</span>
  <span class="forecast-revenue">${f['projected_revenue']:,} <span style="color:#6a5060;font-size:0.75rem;">± ${f['revenue_std']:,}</span></span>
  <span class="forecast-sub">~{f['projected_attendance']:.0f} guests &nbsp;·&nbsp; ${f['projected_avg_spend']:.2f}/guest</span>
  <span class="{trend_cls}">{trend_lbl}</span>
  <span class="forecast-pts">{pts_label}</span>
</div>"""
                st.markdown(f'<div style="margin:0.3rem 0;">{rows_html}</div>', unsafe_allow_html=True)

        st.subheader("Full recommendations")
        for rec in results["recommendations"]:
            st.markdown(f"- {rec}")

        # ── Per-event metrics (most recent 30) ───────────────────────────
        st.subheader("Per-event metrics")
        _recent = metrics.tail(30)
        if len(metrics) > 30:
            st.caption(f"Showing the most recent 30 of {len(metrics):,} events.")
        st.dataframe(_recent, use_container_width=True, hide_index=True)

        # ── Charts: last 15 events, always pinning all-time best & worst ──
        _last15 = metrics.tail(15)
        _hi = metrics.loc[[metrics["total_sales"].idxmax()]]
        _lo = metrics.loc[[metrics["total_sales"].idxmin()]]
        _chart = (
            pd.concat([_last15, _hi, _lo])
            .drop_duplicates(subset="event_id")
            .sort_values("date")
            .copy()
        )
        # Unique label so repeated event names (e.g. recurring DJ Night) don't collapse.
        _chart["label"] = _chart["date"].astype(str) + "  " + _chart["event_name"]
        _chart = _chart.set_index("label")

        st.subheader("Total sales by event")
        st.caption("Most recent 15 events, plus the all-time highest and lowest performers.")
        st.bar_chart(_chart["total_sales"])

        st.subheader("Average spend per guest by event")
        st.bar_chart(_chart["avg_spend_per_guest"])

        if _show_pf_legend:
            st.markdown(
                f'<div class="pf-legend">{pf_badge_html()} &nbsp;{PF_LEGEND} '
                f'(peak-time prediction activates once the Customer Flow feed is connected).</div>',
                unsafe_allow_html=True,
            )

        if results.get("report_path"):
            st.caption(f"Report saved to: {results['report_path']}")

# ── Log Event ───────────────────────────────────────────────────────────────
with tab_log:
    st.subheader("Log a new event")
    st.markdown("Fill this in after each event night. All fields are required.")

    EVENT_TYPES = {
        "DJ Night": "dj",
        "Live Music": "live_music",
        "Trivia Night": "trivia",
        "Comedy Night": "comedy",
        "Wine / Spirits Tasting": "tasting",
        "Open Mic": "open_mic",
        "Other": "other",
    }

    with st.form("log_event_form", clear_on_submit=True):
        col1, col2 = st.columns(2)

        with col1:
            event_name = st.text_input("Event name *", placeholder="e.g. Friday Jazz Night")
            event_type_label = st.selectbox("Event type *", list(EVENT_TYPES.keys()))
            event_date = st.date_input("Date *", value=date.today())
            capacity = st.number_input("Venue capacity", min_value=1, value=100)

        with col2:
            ticket_price = st.number_input("Ticket price ($)", min_value=0.0, value=0.0, step=1.0)
            promo_spend = st.number_input("Promo / marketing spend ($)", min_value=0.0, value=0.0, step=5.0)
            bar_sales = st.number_input("Bar sales ($) *", min_value=0.0, value=0.0, step=10.0)
            food_sales = st.number_input("Food sales ($)", min_value=0.0, value=0.0, step=10.0)

        col3, col4 = st.columns(2)
        with col3:
            attendance = st.number_input(
                "Attendance (people who came) *", min_value=0, value=0, step=1
            )
        with col4:
            peak_occupancy = st.number_input(
                "Peak occupancy (most people at one time) *",
                min_value=0, value=0, step=1,
                help="The highest number of people in the venue at the same time during the event."
            )

        submitted = st.form_submit_button("Save event", type="primary")

    if submitted:
        errors = []
        if not event_name.strip():
            errors.append("Event name is required.")
        if attendance == 0:
            errors.append("Attendance must be greater than 0.")
        if bar_sales == 0 and food_sales == 0:
            errors.append("Enter at least bar sales or food sales.")

        if errors:
            for err in errors:
                st.error(err)
        else:
            insert_event({
                "event_name": event_name.strip(),
                "event_type": EVENT_TYPES[event_type_label],
                "date": event_date.isoformat(),
                "day_of_week": event_date.strftime("%A"),
                "capacity": capacity,
                "ticket_price": ticket_price,
                "promo_spend": promo_spend,
                "bar_sales": bar_sales,
                "food_sales": food_sales,
                "attendance": attendance,
                "peak_occupancy": peak_occupancy,
            })
            # Clear the cached agent result so Event Intelligence tab shows new data.
            run_event_agent.clear()
            st.success(f"'{event_name}' saved! Switch to the Event Intelligence tab to see updated insights.")

# ── Customer Flow (placeholder) ─────────────────────────────────────────────
with tab_flow:
    st.subheader("Customer Flow Agent")
    st.info(CustomerFlowAgent().run()["message"])

# ── Marketing ────────────────────────────────────────────────────────────────
with tab_marketing:
    st.subheader("Marketing Intelligence Agent")
    st.caption("Turns your event analytics into ready-to-post Instagram copy.")

    marketing_results = run_event_agent()
    marketing_summary = marketing_results.get("summary")
    marketing_recs = marketing_results.get("recommendations", [])

    if not marketing_summary:
        st.info("No event data yet. Log an event first, then come back here.")
    else:
        if st.button("✨ Generate social copy", type="primary"):
            with st.spinner("Claude is drafting your posts…"):
                output = MarketingAgent().generate_promotions(
                    event_summary=marketing_summary,
                    recommendations=marketing_recs,
                )

            if output["status"] == "ok":
                st.session_state["marketing_copy"] = output["copy"]
            elif output["status"] == "no_api_key":
                st.warning(output["message"])
                st.markdown(
                    "**To enable:** add `anthropic_api_key = \"sk-ant-...\"` "
                    "to `.streamlit/secrets.toml` and restart the app."
                )
            else:
                st.error(output["message"])

        if st.session_state.get("marketing_copy"):
            st.markdown(st.session_state["marketing_copy"])
            st.code(st.session_state["marketing_copy"], language=None)

# ── Daily Report ─────────────────────────────────────────────────────────────
with tab_report:
    st.subheader("Daily Business Report")
    st.caption("Auto-generated each morning. Summarizes the previous day's performance.")

    # ── Weekly recap delivery (placeholder for authenticated users) ──────────
    # Stores the destination address; the scheduled weekly-recap email job
    # (held until Google Calendar auth is wired) will read it via get_setting.
    with st.expander("✉️ Weekly recap delivery"):
        st.caption(
            "Email a weekly performance recap to this address. "
            "Sent once a week, not daily. Leave blank to disable."
        )
        _current_email = get_setting("report_email", "") or ""
        _email_in = st.text_input(
            "Report email destination",
            value=_current_email,
            placeholder="owner@example.com",
            help="Where the weekly recap email is delivered.",
        )
        if st.button("Save delivery settings"):
            _val = _email_in.strip()
            if _val and ("@" not in _val or "." not in _val.split("@")[-1]):
                st.error("Enter a valid email address (e.g. owner@example.com).")
            else:
                set_setting("report_email", _val)
                st.success(
                    f"Weekly recaps will be sent to {_val}."
                    if _val else "Weekly recap email disabled."
                )
        st.caption(
            "⏳ Scheduled sending activates once Google Calendar is connected — "
            "this only saves the destination for now."
        )

    col_run, col_spacer = st.columns([1, 3])
    with col_run:
        if st.button("▶ Run report now", type="primary"):
            with st.spinner("Generating report…"):
                try:
                    result = DailyReportAgent().run()
                    st.session_state["daily_report_text"] = result["report_text"]
                    st.success("Report generated.")
                except Exception as e:
                    st.error(f"Failed to generate report: {e}")

    latest = load_latest_daily_report()
    report_text = st.session_state.get("daily_report_text") or (latest["report_text"] if latest else None)

    if report_text:
        st.markdown(report_text)
        if latest:
            st.caption(f"Generated: {latest['generated_at']}")
    else:
        st.info("No report yet. Click **Run report now** to generate one, or wait for the nightly scheduled run.")

    st.divider()
    st.subheader("Report history")
    history = load_daily_reports(limit=30)
    if not history.empty:
        selected_date = st.selectbox(
            "View a past report",
            options=history["report_date"].tolist(),
            format_func=str,
        )
        if selected_date:
            row = history[history["report_date"] == selected_date].iloc[0]
            st.markdown(row["report_text"])
    else:
        st.caption("No historical reports yet.")

# ── Booking Optimizer ────────────────────────────────────────────────────────
with tab_optimizer:
    st.subheader("Booking Optimizer")
    st.caption("3-week AI-recommended event calendar. Each week is generated once and retained until it passes.")

    _event_results = run_event_agent()

    with st.spinner("Loading schedule…"):
        _opt = BookingOptimizerAgent().run(_event_results)

    # Always render the calendar whenever a schedule exists (cached or freshly
    # generated). The agent only calls Opus when a key is present AND a week is
    # missing from cache, so cached weeks still show without a key.
    if not _opt["weeks"]:
        st.warning(
            "No schedule available yet. Set ANTHROPIC_API_KEY in "
            ".streamlit/secrets.toml to generate one."
        )
    else:
        _TYPE_DISPLAY_DASH = {
            "dj": "DJ Night", "live_music": "Live Music", "trivia": "Trivia Night",
            "comedy": "Comedy Night", "tasting": "Wine & Spirits Tasting",
            "open_mic": "Open Mic", "other": "Other",
        }

        # ── Previous week ────────────────────────────────────────────────
        from datetime import date as _date, timedelta as _td
        _prev_monday = (_date.today() - _td(days=_date.today().weekday())) - _td(weeks=1)
        _prev_sunday = _prev_monday + _td(days=6)

        st.markdown(f"#### Last week &nbsp;<span style='font-family:Jost;font-size:0.8rem;color:#7a5a64;font-weight:300;'>{_prev_monday.strftime('%b %d')} – {_prev_sunday.strftime('%b %d')}</span>", unsafe_allow_html=True)

        _prev = _opt["previous_week_events"]
        if _prev.empty:
            st.caption("No events logged for last week.")
        else:
            _prev_rows = ""
            for _, _row in _prev.iterrows():
                _rev = float(_row.get("bar_sales", 0)) + float(_row.get("food_sales", 0))
                _name = _row["event_name"]
                _peak = int(_row.get("peak_occupancy", 0))
                _prev_rows += f"""
<div class="opt-prev-row">
  <span class="opt-event-date">{_row['date']}</span>
  <span class="opt-event-name">{_name}</span>
  <span class="opt-event-rev">${_rev:,.0f}</span>
  <span class="opt-event-factor">peak {_peak} guests</span>
</div>"""
            st.markdown(f'<div style="margin-bottom:1.4rem;">{_prev_rows}</div>', unsafe_allow_html=True)

        st.divider()

        # ── 3-week forward schedule (calendar view) ──────────────────────
        st.markdown("#### Recommended schedule")
        st.caption("Hover any event for the booking rationale and actual-vs-predicted.")

        _actuals_by_date = {a["date"]: a for a in _opt.get("actuals", [])}
        _DAYNAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

        def _esc(_s):
            return (str(_s) if _s is not None else "").replace(
                "&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        # Shared weekday header (columns align with each week's grid).
        _wd_html = "".join(f'<div class="cal-weekday">{_d}</div>' for _d in _DAYNAMES)
        st.markdown(f'<div class="cal-weekday-row">{_wd_html}</div>', unsafe_allow_html=True)

        for _week in _opt["weeks"]:
            _ws   = _week["week_start"]
            _we   = _ws + _td(days=6)
            _sched = _week["schedule"]
            _cls  = "opt-week-new" if _week["is_new"] else "opt-week-retained"
            _badge = '<span class="opt-new-badge">new</span>' if _week["is_new"] else ""

            _by_date = {ev["date"]: ev for ev in _sched.get("events", [])}

            _cells = ""
            for _i in range(7):
                _day  = _ws + _td(days=_i)
                _dstr = _day.isoformat()
                _ev   = _by_date.get(_dstr)

                if not _ev:
                    _cells += (
                        '<div class="cal-cell cal-cell-empty">'
                        f'<div class="cal-daynum">{_day.strftime("%b %-d")}</div></div>'
                    )
                    continue

                _dname  = _TYPE_DISPLAY_DASH.get(_ev["event_type"], _ev.get("display_name", _ev["event_type"]))
                _factor = _ev.get("key_factor", "")
                _proj   = _ev.get("projected_revenue", 0)
                _exp_html = '<div class="cal-exp">◇ experiment</div>' if _factor.lower().startswith("experiment") else ""

                _actual = _actuals_by_date.get(_dstr)
                _actual_cell = ""
                _actual_tip = ""
                if _actual:
                    _delta = _actual["revenue_delta"]
                    _dpct  = _actual.get("revenue_delta_pct", 0) or 0
                    _acls  = "cal-ev-actual-pos" if _delta >= 0 else "cal-ev-actual-neg"
                    _sign  = "+" if _delta >= 0 else ""
                    _actual_cell = (
                        f'<div class="{_acls}">act ${_actual["actual_revenue"]:,.0f} '
                        f'({_sign}{_dpct:.0f}%)</div>'
                    )
                    _actual_tip = (
                        '<div class="cal-tip-label">Actual</div>'
                        f'<div class="cal-tip-row">${_actual["actual_revenue"]:,.0f} '
                        f'({_sign}{_dpct:.1f}%) · {_actual["actual_attendance"]} guests</div>'
                    )

                _tip = (
                    '<div class="cal-tip">'
                    f'<div class="cal-tip-title">{_esc(_dname)}</div>'
                    f'<div class="cal-tip-date">{_day.strftime("%A, %b %-d, %Y")}</div>'
                    '<div class="cal-tip-label">Projected revenue</div>'
                    f'<div class="cal-tip-row">${_proj:,}</div>'
                    '<div class="cal-tip-label">Why this booking</div>'
                    f'<div class="cal-tip-row">{_esc(_factor) or "—"}</div>'
                    f'{_actual_tip}'
                    '</div>'
                )

                _cells += (
                    '<div class="cal-cell">'
                    f'<div class="cal-daynum">{_day.strftime("%b %-d")}</div>'
                    '<div class="cal-event">'
                    f'<div class="cal-ev-name">{_esc(_dname)}</div>'
                    f'<div class="cal-ev-rev">${_proj:,}</div>'
                    f'{_exp_html}{_actual_cell}{_tip}'
                    '</div></div>'
                )

            st.markdown(f"""
<div class="{_cls}">
  <div class="opt-week-header">{_ws.strftime('%b %d')} – {_we.strftime('%b %d, %Y')} {_badge}</div>
  <div class="cal-grid">{_cells}</div>
</div>""", unsafe_allow_html=True)

        # ── Data caption ─────────────────────────────────────────────────
        st.markdown(
            f"<p style='font-family:Jost,sans-serif;font-size:0.68rem;color:#6a5060;"
            f"letter-spacing:0.08em;margin-top:0.5rem;'>"
            f"data fields analyzed: {_opt['data_fields_analyzed']:,}</p>",
            unsafe_allow_html=True,
        )

        # ── Actual vs predicted summary ──────────────────────────────────
        if _opt.get("actuals"):
            st.divider()
            st.markdown("#### Actual vs. predicted")
            for _a in _opt["actuals"]:
                _delta  = _a["revenue_delta"]
                _dpct   = _a.get("revenue_delta_pct", 0) or 0
                _color  = "#7ec99a" if _delta >= 0 else "#c97a7a"
                _sign   = "+" if _delta >= 0 else ""
                st.markdown(
                    f"<div style='font-family:Jost,sans-serif;font-size:0.85rem;"
                    f"color:#e0ccd2;padding:0.3rem 0;border-bottom:1px solid rgba(201,107,126,0.08);'>"
                    f"<b>{_a['date']}</b> &nbsp;·&nbsp; "
                    f"predicted ${_a['predicted_revenue']:,} &nbsp;→&nbsp; "
                    f"actual <span style='color:{_color};'>${_a['actual_revenue']:,.0f} "
                    f"({_sign}{_dpct:.1f}%)</span> &nbsp;·&nbsp; "
                    f"{_a['actual_attendance']} guests"
                    f"</div>",
                    unsafe_allow_html=True,
                )
