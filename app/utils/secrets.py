"""Load Streamlit secrets into environment variables."""

import json
import os

import streamlit as st


def load_secrets_to_env() -> None:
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
