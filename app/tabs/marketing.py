"""Marketing tab."""

import streamlit as st

from agents.marketing_agent import MarketingAgent


def render_marketing_tab(results: dict) -> None:
    st.subheader("Marketing Intelligence")
    st.caption("Turns your event analytics into ready-to-post Instagram copy.")

    summary = results.get("summary")
    recommendations = results.get("recommendations", [])

    if not summary or summary.get("event_count", 0) == 0:
        st.info("No event data yet. Log an event first, then come back here.")
        return

    if st.button("✨ Generate social copy", type="primary"):
        with st.spinner("Claude is drafting your posts…"):
            output = MarketingAgent().generate_promotions(
                event_summary=summary,
                recommendations=recommendations,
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
