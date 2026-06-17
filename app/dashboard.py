"""
app/dashboard.py
----------------
Business owner dashboard for the Venue Intelligence app.

RUN WITH:
    streamlit run app/dashboard.py
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

# Make project-root imports work regardless of which directory Streamlit runs from.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import pandas as pd

from agents.event_intelligence_agent import EventIntelligenceAgent
from agents.customer_flow_agent import CustomerFlowAgent
from agents.marketing_agent import MarketingAgent
from agents.daily_report_agent import DailyReportAgent
from agents.booking_optimizer_agent import BookingOptimizerAgent
from database.db import insert_event, load_daily_reports, load_latest_daily_report, load_toast_sync_status
from integrations.toast_status import (
    default_sync_date,
    is_toast_configured,
    run_toast_dry_sync,
    run_toast_live_sync,
    test_toast_connection,
    toast_credential_flags,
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
        if "toast_client_id" in st.secrets:
            os.environ.setdefault("TOAST_CLIENT_ID", st.secrets["toast_client_id"])
        if "toast_client_secret" in st.secrets:
            os.environ.setdefault("TOAST_CLIENT_SECRET", st.secrets["toast_client_secret"])
        if "toast_restaurant_guid" in st.secrets:
            os.environ.setdefault("TOAST_RESTAURANT_GUID", st.secrets["toast_restaurant_guid"])
        if "toast_api_host" in st.secrets:
            os.environ.setdefault("TOAST_API_HOST", st.secrets["toast_api_host"])
    except Exception:
        pass


_load_secrets_to_env()

import logging
logging.basicConfig(level=logging.INFO)
_db_backend = "Postgres" if os.environ.get("DATABASE_URL") else "SQLite"
logging.info(f"[venue-intelligence] Database backend: {_db_backend}")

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
</style>
""", unsafe_allow_html=True)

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
# ---------------------------------------------------------------------------
@st.cache_data(ttl=300)
def run_event_agent() -> dict:
    return EventIntelligenceAgent().run(write_report=True)


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_events, tab_log, tab_toast, tab_flow, tab_marketing, tab_report, tab_optimizer = st.tabs(
    [
        "🌹 Event Intelligence",
        "✦ Log Event",
        "◈ Connect Toast",
        "◈ Customer Flow",
        "✦ Marketing",
        "◈ Daily Report",
        "📅 Optimizer",
    ]
)

# ── Event Intelligence ──────────────────────────────────────────────────────
with tab_events:
    results = run_event_agent()
    metrics = results["metrics"]

    # ⚠ TESTING PHASE — remove this block before final deployment ⚠
    # Checks for synthetic [TEST] events inserted by data/test_phase_seed.py.
    # Run `python data/test_phase_seed.py --purge` to remove all test data.
    if not metrics.empty and metrics["event_name"].str.startswith("[TEST]").any():
        test_count = metrics["event_name"].str.startswith("[TEST]").sum()
        st.warning(
            f"**Testing phase active** — {test_count} synthetic test event(s) are included "
            "in this data. Run `python data/test_phase_seed.py --purge` and remove this "
            "banner before final deployment.",
            icon="⚠️",
        )

    if metrics.empty:
        st.info("No events logged yet. Use the **Log Event** tab to add your first event.")
    else:
        summary = results["summary"]
        trends = results.get("trends", {})
        W = trends.get("window_days", 30)

        def _fmt_delta(pct):
            return f"{pct:+.1f}%" if pct is not None else None

        st.subheader(f"Last {W} days")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Events",
            trends.get("current_event_count", summary["event_count"]),
            delta=f"{trends.get('current_event_count', 0) - trends.get('prior_event_count', 0):+d} vs prior {W}d"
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

        # ── Forecast widget ──────────────────────────────────────────────
        forecasts = results.get("forecasts", [])
        if forecasts:
            st.subheader("Next event forecasts")
            st.caption("Projected performance based on historical averages per event type.")

            _TREND_LABEL = {"up": "↑ trending up", "down": "↓ trending down", "stable": "→ stable"}
            _TREND_CLASS = {"up": "forecast-trend-up", "down": "forecast-trend-down", "stable": "forecast-trend-stable"}

            TYPE_DISPLAY = {
                "dj": "DJ Night", "live_music": "Live Music", "trivia": "Trivia Night",
                "comedy": "Comedy Night", "tasting": "Wine / Spirits Tasting",
                "open_mic": "Open Mic", "other": "Other",
            }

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

            st.markdown(f'<div style="margin:0.5rem 0 1.5rem;">{rows_html}</div>', unsafe_allow_html=True)

        st.subheader("Full recommendations")
        for rec in results["recommendations"]:
            st.markdown(f"- {rec}")

        st.subheader("Per-event metrics")
        st.dataframe(metrics, use_container_width=True, hide_index=True)

        st.subheader("Total sales by event")
        st.bar_chart(metrics.set_index("event_name")["total_sales"])

        st.subheader("Average spend per guest by event")
        st.bar_chart(metrics.set_index("event_name")["avg_spend_per_guest"])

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

# ── Connect Toast ─────────────────────────────────────────────────────────────
with tab_toast:
    st.subheader("Connect Toast POS")
    st.caption(
        "Pull nightly bar and food sales from Toast into your event database. "
        "Read-only — your app never writes back to Toast."
    )

    creds = toast_credential_flags()
    configured = is_toast_configured()
    sync_status = load_toast_sync_status()

    if configured:
        st.success("Credentials detected — ready to test or sync.")
    else:
        st.warning(
            "Toast credentials are not configured yet. Add them to "
            "`.streamlit/secrets.toml` (local) or Streamlit Cloud secrets (production)."
        )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Client ID", "Set" if creds["TOAST_CLIENT_ID"] else "Missing")
    c2.metric("Client Secret", "Set" if creds["TOAST_CLIENT_SECRET"] else "Missing")
    c3.metric("Restaurant GUID", "Set" if creds["TOAST_RESTAURANT_GUID"] else "Missing")
    c4.metric("Nights synced", sync_status["synced_nights"])

    if sync_status["last_synced_at"]:
        st.info(
            f"Last sync: **{sync_status['last_synced_at']}** "
            f"(business date {sync_status['last_synced_date']})"
        )
    else:
        st.info("No Toast sync has run yet.")

    with st.expander("Setup checklist (bar owner + you)", expanded=not configured):
        st.markdown(
            """
**Bar owner**
1. Confirm Toast **Restaurant Management Suite Essentials** or higher.
2. Enable **8.4 Manage Integrations** permission in Toast Web.
3. Toast Web → **Integrations → Manage credentials** → create read-only credentials.
4. Enable **`orders:read`** scope for the venue location.
5. Send you the **Client ID**, **Client Secret**, and **Restaurant GUID** securely.

**You (app designer)**
1. Add credentials to `.streamlit/secrets.toml` (see `.streamlit/secrets.toml.example`).
2. Click **Test connection** below.
3. Run a **dry-run sync** for a recent night and compare totals to Toast's report.
4. Run **Sync to database** or wait for the nightly GitHub Action.
            """
        )

    with st.expander("What we read / what stays manual"):
        st.markdown(
            """
| From Toast (automatic) | Stays manual |
|----------------------|--------------|
| Bar sales | Event name & type |
| Food sales | Attendance |
| Transaction count | Peak occupancy |
| Business date | Promo spend |

Card numbers and full guest PII are **not** stored. Credentials live only in server-side secrets.
            """
        )

    st.divider()
    st.markdown("#### Test & sync")

    col_test, col_date = st.columns([1, 2])
    with col_test:
        test_clicked = st.button("Test connection", type="secondary", use_container_width=True)
    with col_date:
        sync_date = st.date_input("Business date", value=default_sync_date())

    col_dry, col_live = st.columns(2)
    with col_dry:
        dry_clicked = st.button("Dry-run sync (no save)", use_container_width=True)
    with col_live:
        live_clicked = st.button("Sync to database", type="primary", use_container_width=True)

    if test_clicked:
        with st.spinner("Authenticating with Toast…"):
            result = test_toast_connection()
        if result["status"] == "ok":
            st.success(result["message"])
        elif result["status"] == "config":
            st.warning(result["message"])
        else:
            st.error(result["message"])

    if dry_clicked:
        with st.spinner(f"Fetching Toast orders for {sync_date.isoformat()}…"):
            result = run_toast_dry_sync(sync_date)
        if result.get("status") in ("config", "error"):
            st.error(result.get("error", "Sync failed."))
        else:
            st.success("Dry-run complete — nothing written to the database.")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Bar sales", f"${result['bar_sales']:,.2f}")
            m2.metric("Food sales", f"${result['food_sales']:,.2f}")
            m3.metric("Transactions", result["transactions"])
            m4.metric("Orders fetched", result["order_count"])
            if result.get("category_totals"):
                st.markdown("**Sales by Toast category**")
                st.dataframe(
                    [
                        {"category": k, "amount": v}
                        for k, v in result["category_totals"].items()
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

    if live_clicked:
        if not configured:
            st.error("Configure Toast credentials before running a live sync.")
        else:
            with st.spinner(f"Syncing {sync_date.isoformat()} to database…"):
                result = run_toast_live_sync(sync_date)
            if result.get("status") in ("config", "error"):
                st.error(result.get("error", "Sync failed."))
            else:
                run_event_agent.clear()
                st.success(
                    f"Synced **{sync_date.isoformat()}** → event `{result['event_id']}` "
                    f"(${result['bar_sales'] + result['food_sales']:,.2f} total)."
                )
                st.json(result)

    st.divider()
    st.markdown("#### Recent Toast syncs")
    recent = sync_status["recent"]
    if recent.empty:
        st.caption("No synced nights yet. Run a live sync or wait for the nightly job.")
    else:
        display = recent.copy()
        display["bar_sales"] = pd.to_numeric(display["bar_sales"], errors="coerce").map(
            lambda v: f"${v:,.2f}"
        )
        display["food_sales"] = pd.to_numeric(display["food_sales"], errors="coerce").map(
            lambda v: f"${v:,.2f}"
        )
        st.dataframe(
            display[
                ["date", "event_name", "bar_sales", "food_sales", "transactions", "toast_synced_at"]
            ],
            use_container_width=True,
            hide_index=True,
        )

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

    if not os.environ.get("ANTHROPIC_API_KEY"):
        st.warning("ANTHROPIC_API_KEY is required to generate schedules. Add it to .streamlit/secrets.toml.")
    else:
        with st.spinner("Loading schedule…"):
            _opt = BookingOptimizerAgent().run(_event_results)

        if _opt.get("error_message"):
            st.error(_opt["error_message"])

        if not _opt["weeks"] and not _opt.get("error_message"):
            st.info("No schedule available yet. Cached weeks appear here after the first successful generation.")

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

        # ── 3-week forward schedule ──────────────────────────────────────
        st.markdown("#### Recommended schedule")

        _actuals_by_date = {a["date"]: a for a in _opt.get("actuals", [])}

        for _week in _opt["weeks"]:
            _ws   = _week["week_start"]
            _we   = _ws + _td(days=6)
            _sched = _week["schedule"]
            _cls  = "opt-week-new" if _week["is_new"] else "opt-week-retained"
            _badge = '<span class="opt-new-badge">new</span>' if _week["is_new"] else ""

            _event_rows = ""
            for _ev in _sched.get("events", []):
                _dname  = _TYPE_DISPLAY_DASH.get(_ev["event_type"], _ev.get("display_name", _ev["event_type"]))
                _factor = _ev.get("key_factor", "")
                _actual = _actuals_by_date.get(_ev["date"])

                if _actual:
                    _delta   = _actual["revenue_delta"]
                    _dpct    = _actual.get("revenue_delta_pct", 0) or 0
                    _dcls    = "opt-actual-badge-pos" if _delta >= 0 else "opt-actual-badge-neg"
                    _dsign   = "+" if _delta >= 0 else ""
                    _actual_html = (
                        f'<span class="{_dcls}">'
                        f'actual ${_actual["actual_revenue"]:,.0f} ({_dsign}{_dpct:.1f}%)'
                        f'</span>'
                    )
                else:
                    _actual_html = ""

                _event_rows += f"""
<div class="opt-event-row">
  <span class="opt-event-date">{_ev['date']} {_ev.get('day_of_week','')[:3]}</span>
  <span class="opt-event-name">{_dname}</span>
  <span class="opt-event-rev">${_ev['projected_revenue']:,}</span>
  <span class="opt-event-factor">{_factor}</span>
  {_actual_html}
</div>"""

            st.markdown(f"""
<div class="{_cls}">
  <div class="opt-week-header">
    {_ws.strftime('%b %d')} – {_we.strftime('%b %d, %Y')} {_badge}
  </div>
  {_event_rows}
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
