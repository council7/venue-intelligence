"""
integrations/toast_client.py
------------------------------
Toast POS API client: authenticate, fetch orders for a business date,
and aggregate bar/food sales using category mapping.

Environment variables:
  TOAST_CLIENT_ID          — from Toast developer portal
  TOAST_CLIENT_SECRET      — from Toast developer portal
  TOAST_RESTAURANT_GUID    — location GUID (owner finds in Toast Web)
  TOAST_API_HOST           — optional; defaults to production API host

Docs: https://doc.toasttab.com/doc/devguide/authentication.html
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.utils.config import get_secret

DEFAULT_API_HOST = "https://ws-api.toasttab.com"
MAPPING_PATH = Path(__file__).resolve().parent / "toast_category_mapping.json"


@dataclass
class ToastDailySales:
    """Aggregated sales for one Toast business date."""

    business_date: str  # ISO YYYY-MM-DD
    bar_sales: float
    food_sales: float
    transactions: int
    order_count: int
    category_totals: dict[str, float]


class ToastConfigError(ValueError):
    """Missing or invalid Toast configuration."""


class ToastAPIError(RuntimeError):
    """Toast API returned an error response."""


def _require_env(name: str) -> str:
    from app.utils.config import get_secret

    value = (get_secret(name) or "").strip()
    if not value:
        raise ToastConfigError(f"{name} is not set")
    return value


def load_category_mapping(path: Path | None = None) -> dict:
    mapping_path = path or MAPPING_PATH
    with mapping_path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _category_bucket(category_name: str | None, mapping: dict) -> str:
    if not category_name:
        return mapping.get("default_bucket", "bar")

    normalized = category_name.strip().lower()
    for bucket in ("bar", "food"):
        for label in mapping.get(bucket, []):
            if normalized == label.strip().lower():
                return bucket
    return mapping.get("default_bucket", "bar")


def _json_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    body: dict | None = None,
) -> dict | list:
    data = None
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        req_headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ToastAPIError(f"Toast API {exc.code} for {url}: {detail}") from exc


class ToastClient:
    """Minimal Toast Orders API client for nightly sales sync."""

    def __init__(
        self,
        *,
        client_id: str | None = None,
        client_secret: str | None = None,
        restaurant_guid: str | None = None,
        api_host: str | None = None,
        category_mapping: dict | None = None,
    ) -> None:
        self.client_id = client_id or _require_env("TOAST_CLIENT_ID")
        self.client_secret = client_secret or _require_env("TOAST_CLIENT_SECRET")
        self.restaurant_guid = restaurant_guid or _require_env("TOAST_RESTAURANT_GUID")
        self.api_host = (api_host or get_secret("TOAST_API_HOST") or DEFAULT_API_HOST).rstrip("/")
        self.category_mapping = category_mapping or load_category_mapping()
        self._token: str | None = None
        self._token_expires_at: float = 0.0

    def authenticate(self) -> str:
        if self._token and time.time() < self._token_expires_at - 60:
            return self._token

        payload = {
            "clientId": self.client_id,
            "clientSecret": self.client_secret,
            "userAccessType": "TOAST_MACHINE_CLIENT",
        }
        result = _json_request(
            "POST",
            f"{self.api_host}/authentication/v1/authentication/login",
            body=payload,
        )
        token_block = result.get("token") or {}
        access_token = token_block.get("accessToken")
        if not access_token:
            raise ToastAPIError(f"Toast login did not return accessToken: {result}")

        expires_in = int(token_block.get("expiresIn") or 3600)
        self._token = access_token
        self._token_expires_at = time.time() + expires_in
        return access_token

    def _auth_headers(self) -> dict[str, str]:
        token = self.authenticate()
        return {
            "Authorization": f"Bearer {token}",
            "Toast-Restaurant-External-ID": self.restaurant_guid,
        }

    @staticmethod
    def _business_date_param(target_date: date) -> str:
        return target_date.strftime("%Y%m%d")

    @staticmethod
    def _iso_date(target_date: date) -> str:
        return target_date.isoformat()

    def fetch_orders_for_date(self, target_date: date) -> list[dict]:
        """Return all orders for a Toast business date (paginated)."""
        business_date = self._business_date_param(target_date)
        page = 1
        page_size = 100
        orders: list[dict] = []

        while True:
            query = (
                f"businessDate={business_date}"
                f"&page={page}"
                f"&pageSize={page_size}"
            )
            url = f"{self.api_host}/orders/v2/ordersBulk?{query}"
            batch = _json_request("GET", url, headers=self._auth_headers())
            if not isinstance(batch, list):
                raise ToastAPIError(f"Expected order list, got: {type(batch).__name__}")
            if not batch:
                break
            orders.extend(batch)
            if len(batch) < page_size:
                break
            page += 1

        return orders

    def aggregate_daily_sales(self, orders: list[dict], target_date: date) -> ToastDailySales:
        """Sum bar/food revenue and count paid checks from raw Toast orders."""
        bar_sales = 0.0
        food_sales = 0.0
        transactions = 0
        category_totals: dict[str, float] = {}

        for order in orders:
            if order.get("voided") or order.get("deleted"):
                continue

            for check in order.get("checks") or []:
                if check.get("voided") or check.get("deleted"):
                    continue

                check_has_revenue = False
                for selection in check.get("selections") or []:
                    if selection.get("voided"):
                        continue

                    amount = float(selection.get("price") or 0)
                    if amount <= 0:
                        continue

                    category = (selection.get("salesCategory") or {}).get("name")
                    bucket = _category_bucket(category, self.category_mapping)
                    label = category or "(uncategorized)"
                    category_totals[label] = category_totals.get(label, 0.0) + amount

                    if bucket == "food":
                        food_sales += amount
                    else:
                        bar_sales += amount
                    check_has_revenue = True

                if check_has_revenue and (check.get("paymentStatus") == "CLOSED" or check.get("paidDate")):
                    transactions += 1

        return ToastDailySales(
            business_date=self._iso_date(target_date),
            bar_sales=round(bar_sales, 2),
            food_sales=round(food_sales, 2),
            transactions=transactions,
            order_count=len(orders),
            category_totals={k: round(v, 2) for k, v in sorted(category_totals.items())},
        )

    def fetch_daily_sales(self, target_date: date) -> ToastDailySales:
        orders = self.fetch_orders_for_date(target_date)
        return self.aggregate_daily_sales(orders, target_date)
