"""Read configuration from environment variables or Streamlit secrets."""

import json
import os

_SECRET_KEYS: dict[str, str] = {
    "DATABASE_URL": "database_url",
    "ANTHROPIC_API_KEY": "anthropic_api_key",
    "TOAST_CLIENT_ID": "toast_client_id",
    "TOAST_CLIENT_SECRET": "toast_client_secret",
    "TOAST_RESTAURANT_GUID": "toast_restaurant_guid",
    "TOAST_API_HOST": "toast_api_host",
    "SPREADSHEET_ID": "spreadsheet_id",
    "APP_PASSWORD": "app_password",
}


def get_secret(env_name: str, default: str | None = None) -> str | None:
    """Return a secret, preferring process env (CI) over Streamlit secrets (app)."""
    val = os.environ.get(env_name, "").strip()
    if val:
        return val
    secret_key = _SECRET_KEYS.get(env_name, env_name.lower())
    try:
        import streamlit as st

        if secret_key in st.secrets:
            raw = st.secrets[secret_key]
            return str(raw).strip() if raw is not None else default
    except Exception:
        pass
    return default


def get_gcp_service_account_json() -> str | None:
    """Return GCP service account JSON from env or Streamlit secrets."""
    val = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    if val:
        return val
    try:
        import streamlit as st

        if "gcp_service_account" in st.secrets:
            return json.dumps(dict(st.secrets["gcp_service_account"]))
    except Exception:
        pass
    return None
