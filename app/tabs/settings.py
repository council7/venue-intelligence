"""Settings tab — Toast, Daily Report, Customer Flow."""

import pandas as pd
import streamlit as st

from agents.customer_flow_agent import CustomerFlowAgent
from agents.daily_report_agent import DailyReportAgent
from app.utils.caching import clear_agent_cache
from app.utils.config import get_secret
from database.db import load_daily_reports, load_latest_daily_report, load_toast_sync_status
from integrations.toast_status import (
    default_sync_date,
    is_toast_configured,
    run_toast_dry_sync,
    run_toast_live_sync,
    test_toast_connection,
    toast_credential_flags,
)


def _render_toast_section() -> None:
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
                    [{"category": k, "amount": v} for k, v in result["category_totals"].items()],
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
                clear_agent_cache()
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


def _render_daily_report_section() -> None:
    st.subheader("Daily Business Report")
    st.caption("Auto-generated each morning. Summarizes the previous day's performance.")

    col_run, _ = st.columns([1, 3])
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
    report_text = st.session_state.get("daily_report_text") or (
        latest["report_text"] if latest else None
    )

    if report_text:
        st.markdown(report_text)
        if latest:
            st.caption(f"Generated: {latest['generated_at']}")
    else:
        st.info(
            "No report yet. Click **Run report now** to generate one, "
            "or wait for the nightly scheduled run."
        )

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


def _render_customer_flow_section() -> None:
    st.subheader("Customer Flow")
    st.info(CustomerFlowAgent().run()["message"])


def render_settings_tab() -> None:
    tab_toast, tab_report, tab_flow = st.tabs(["Toast POS", "Daily Report", "Customer Flow"])
    with tab_toast:
        _render_toast_section()
    with tab_report:
        _render_daily_report_section()
    with tab_flow:
        _render_customer_flow_section()

    st.divider()
    backend = "Postgres" if get_secret("DATABASE_URL") else "SQLite"
    source = "Google Sheets" if get_secret("SPREADSHEET_ID") else "local database"
    st.caption(f"Database: {backend} · Data source: {source}")
