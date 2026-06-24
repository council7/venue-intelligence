"""Shared-password authentication gate for the Streamlit dashboard."""

import hmac

import streamlit as st

from app.utils.config import get_secret


def require_login() -> None:
    """Block all downstream rendering until a correct password is entered."""
    if st.session_state.get("auth_ok"):
        return

    expected = get_secret("APP_PASSWORD")
    if not expected:
        st.error(
            "App password is not configured. Set `app_password` in "
            "`.streamlit/secrets.toml` (local) or Streamlit Cloud secrets (production)."
        )
        st.stop()

    with st.form("login"):
        pw = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", type="primary")
    if submitted:
        if hmac.compare_digest(pw, expected):
            st.session_state["auth_ok"] = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    st.stop()
