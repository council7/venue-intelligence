"""
integrations/toast_status.py
----------------------------
Helpers for the Connect Toast dashboard tab.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.utils.config import get_secret
from integrations.toast_client import ToastAPIError, ToastClient, ToastConfigError
from integrations.toast_sync import run_sync


def toast_credential_flags() -> dict[str, bool]:
    return {
        "TOAST_CLIENT_ID": bool((get_secret("TOAST_CLIENT_ID") or "").strip()),
        "TOAST_CLIENT_SECRET": bool((get_secret("TOAST_CLIENT_SECRET") or "").strip()),
        "TOAST_RESTAURANT_GUID": bool((get_secret("TOAST_RESTAURANT_GUID") or "").strip()),
    }


def is_toast_configured() -> bool:
    return all(toast_credential_flags().values())


def test_toast_connection() -> dict:
    """Authenticate with Toast only — no order fetch."""
    try:
        client = ToastClient()
        client.authenticate()
        host = client.api_host
        return {
            "status": "ok",
            "message": f"Authenticated successfully with Toast ({host}).",
        }
    except ToastConfigError as exc:
        return {"status": "config", "message": str(exc)}
    except ToastAPIError as exc:
        return {"status": "error", "message": str(exc)}
    except Exception as exc:  # noqa: BLE001 — surfaced in UI
        return {"status": "error", "message": str(exc)}


def run_toast_dry_sync(target_date: date) -> dict:
    try:
        return run_sync(target_date, dry_run=True)
    except ToastConfigError as exc:
        return {"status": "config", "error": str(exc)}
    except ToastAPIError as exc:
        return {"status": "error", "error": str(exc)}
    except Exception as exc:  # noqa: BLE001 — surfaced in UI
        return {"status": "error", "error": str(exc)}


def run_toast_live_sync(target_date: date) -> dict:
    try:
        result = run_sync(target_date, dry_run=False)
        result["status"] = "ok"
        return result
    except ToastConfigError as exc:
        return {"status": "config", "error": str(exc)}
    except ToastAPIError as exc:
        return {"status": "error", "error": str(exc)}
    except Exception as exc:  # noqa: BLE001 — surfaced in UI
        return {"status": "error", "error": str(exc)}


def default_sync_date() -> date:
    return date.today() - timedelta(days=1)
