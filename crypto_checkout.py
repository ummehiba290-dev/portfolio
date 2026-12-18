"""NOWPayments hosted-invoice integration; no wallet keys or custody secrets are handled here."""
from __future__ import annotations

import json
import os
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

NOWPAYMENTS_INVOICE_URL = "https://api.nowpayments.io/v1/invoice"
SETTLEMENT_CURRENCY = "usdtbsc"
DEFAULT_IPN_CALLBACK_URL = "https://ummehiba-agency-hq.vercel.app/api/payment-ipn"


class InvoiceConfigurationError(RuntimeError):
    pass


class InvoiceCreationError(RuntimeError):
    pass


def canonical_ipn_callback_url() -> str:
    """Use the production canonical callback; silently retire legacy preview URLs."""
    configured = os.getenv("NOWPAYMENTS_IPN_CALLBACK_URL", "").strip()
    parsed = urlsplit(configured)
    if (parsed.scheme.lower() == "https" and parsed.hostname == "ummehiba-agency-hq.vercel.app"
            and parsed.path == "/api/payment-ipn"):
        return configured
    return DEFAULT_IPN_CALLBACK_URL


def build_invoice_payload(price_amount, *, order_id: str, order_description: str, ipn_callback_url: str | None = None) -> dict:
    """Build a validated USD-priced hosted invoice settled in USDT on BNB Smart Chain."""
    try:
        amount = Decimal(str(price_amount))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("price_amount must be a positive decimal amount") from exc
    if not amount.is_finite() or amount <= 0:
        raise ValueError("price_amount must be a positive decimal amount")
    callback_url = ipn_callback_url or canonical_ipn_callback_url()
    parsed_callback = urlsplit(callback_url)
    if (not order_id or not order_description or parsed_callback.scheme.lower() != "https"
            or parsed_callback.hostname != "ummehiba-agency-hq.vercel.app"
            or parsed_callback.path != "/api/payment-ipn"):
        raise ValueError("order_id, order_description and the canonical HTTPS IPN callback URL are required")
    return {
        "price_amount": float(amount),
        "price_currency": "usd",
        "pay_currency": SETTLEMENT_CURRENCY,
        "ipn_callback_url": callback_url,
        "order_id": str(order_id),
        "order_description": str(order_description)[:500],
    }


def create_invoice(price_amount, *, order_id: str, order_description: str, ipn_callback_url: str | None = None, api_key: str | None = None, timeout: int = 15) -> dict:
    """Create a hosted invoice using the merchant API key; never accepts a private key or payout wallet."""
    key = (api_key or os.getenv("NOWPAYMENTS_API_KEY", "")).strip()
    if not key:
        raise InvoiceConfigurationError("NOWPAYMENTS_API_KEY is not configured")
    payload = build_invoice_payload(
        price_amount, order_id=order_id, order_description=order_description,
        ipn_callback_url=ipn_callback_url,
    )
    request = Request(
        NOWPAYMENTS_INVOICE_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"x-api-key": key, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise InvoiceCreationError(f"NOWPayments rejected invoice creation (HTTP {exc.code})") from exc
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InvoiceCreationError(f"NOWPayments invoice request failed ({type(exc).__name__})") from exc
    if not isinstance(data, dict) or not data.get("invoice_url") or not data.get("id"):
        raise InvoiceCreationError("NOWPayments response did not contain a hosted invoice id and URL")
    invoice_url = str(data["invoice_url"])
    parsed_url = urlsplit(invoice_url)
    if parsed_url.scheme.lower() != "https" or not parsed_url.netloc:
        raise InvoiceCreationError("NOWPayments returned a non-HTTPS or invalid hosted invoice URL")
    data["invoice_url"] = invoice_url
    return data
