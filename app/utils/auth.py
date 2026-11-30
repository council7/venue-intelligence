"""Shared-password authentication gate for the Streamlit dashboard."""

import hmac

import streamlit as st


def require_login() -> None:
    """Block downstream rendering until a correct password is entered."""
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
