"""Shared server-side helpers for portfolio deal payments."""
from __future__ import annotations
import hashlib, hmac, json, os, re, smtplib, urllib.error, urllib.parse, urllib.request
from email_policy import authorize_and_reserve, finish_reservation, canonical_footer, EmailPolicyError
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import make_msgid
from typing import Any

BUSINESS_ADDRESS = "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom"
PORTFOLIO_URL = "https://ummehiba-agency-hq.vercel.app/"

class PaymentConfigurationError(RuntimeError): pass
class PaymentRequestError(RuntimeError): pass

def _env(name: str) -> str:
    return os.getenv(name, "").strip()

def _supabase_config() -> tuple[str, str]:
    url = _env("SUPABASE_URL") or _env("SUPABASE_PROJECT_URL")
    key = _env("SUPABASE_SERVICE_ROLE_KEY") or _env("SUPABASE_SERVICE_KEY")
    if not url or not key:
        raise PaymentConfigurationError("Supabase service credentials are not configured")
    return url.rstrip("/"), key

def _request_json(url: str, *, method="GET", payload=None, headers=None, timeout=15):
    body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode()
    request_headers = {"Accept": "application/json", **(headers or {})}
    if body is not None: request_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=request_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            return json.loads(raw.decode()) if raw else None
    except urllib.error.HTTPError as exc:
        raise PaymentRequestError(f"Upstream request failed (HTTP {exc.code})") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise PaymentRequestError(f"Upstream request failed ({type(exc).__name__})") from exc

def supabase_request(resource: str, *, method="GET", params=None, payload=None, rpc=False, prefer="return=representation"):
    base, key = _supabase_config()
    if not re.fullmatch(r"[a-zA-Z0-9_]+", resource): raise ValueError("Invalid Supabase resource")
    path = f"/rest/v1/rpc/{resource}" if rpc else f"/rest/v1/{resource}"
    query = urllib.parse.urlencode(params or {}, doseq=True)
    return _request_json(base + path + (("?" + query) if query else ""), method=method, payload=payload,
        headers={"apikey": key, "Authorization": f"Bearer {key}", "Prefer": prefer})

def get_inquiry_by_id(inquiry_id: str):
    rows = supabase_request("portfolio_inquiries", params={
        "id": f"eq.{inquiry_id}",
        "select": "id,business_name,client_email,project_tier,project_brief,deal_status,approved_amount_usd,invoice_id,invoice_url",
        "limit": "1"})
    return rows[0] if isinstance(rows, list) and rows else None

def send_client_email(recipient: str, subject: str, body: str) -> str:
    if not recipient or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", recipient): raise ValueError("Invalid client email")
    if any(ch in subject for ch in "\r\n") or not body.strip(): raise ValueError("Invalid email content")
    user, password = _env("GMAIL_USER"), _env("GMAIL_APP_PASSWORD")
    if user.lower() != "ummehiba290@gmail.com" or not password:
        raise PaymentConfigurationError("Canonical Gmail sender credentials are not configured")
    try:
        reservation = authorize_and_reserve(recipient)
    except EmailPolicyError as exc:
        raise PaymentRequestError(str(exc)) from exc
    message = EmailMessage()
    message["Subject"], message["From"], message["To"], message["Reply-To"] = subject, f"Ummehiba Enterprises <{user}>", recipient, user
    message["Message-ID"] = make_msgid(domain="ummehiba.com")
    body = str(body).replace(("https://" + "ummehiba290-dev" + ".github.io/portfolio/"), PORTFOLIO_URL)
    body = body.replace(("https://" + "agency-client-preview" + ".vercel.app"), "https://ummehiba-agency-hq.vercel.app")
    message.set_content(body.rstrip() + "\n\nPortfolio: " + PORTFOLIO_URL + "\nContact: " + user + canonical_footer())
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
            smtp.login(user, password); smtp.send_message(message)
    except Exception as exc:
        finish_reservation(reservation, "FAILED")
        raise PaymentRequestError(f"Gmail delivery failed ({type(exc).__name__})") from exc
    finish_reservation(reservation, "SENT", str(message["Message-ID"]))
    print(f"[GMAIL SMTP] Accepted message Message-ID: {message['Message-ID']}")
    return message["Message-ID"]

def verify_nowpayments_signature(raw_body: bytes, signature: str, secret: str) -> bool:
    if not raw_body or not signature or not secret: return False
    try:
        payload = json.loads(raw_body.decode("utf-8"))
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError): return False
    expected = hmac.new(secret.encode(), canonical, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())

def parse_positive_usd(value: Any) -> Decimal:
    try: amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc: raise ValueError("Amount must be a valid USD decimal") from exc
    if not amount.is_finite() or amount < Decimal("1000") or amount > Decimal("1000000"):
        raise ValueError("Approved deal amount must be between USD 1,000 and USD 1,000,000")
    return amount.quantize(Decimal("0.01"))

def _discord_safe(value: str, limit: int) -> str:
    text = re.sub(r"[\r\n\x00-\x1f]", " ", str(value or ""))
    text = re.sub(r"@(?=everyone|here)", "@\u200b", text, flags=re.IGNORECASE)
    return text[:limit]

def mask_email(value: str) -> str:
    if "@" not in str(value or ""): return "Not available"
    local, domain = str(value).split("@", 1)
    return _discord_safe((local[:1] or "*") + "***@" + domain, 180)

def send_payment_red_alert(inquiry: dict, amount: Decimal, txid: str, *, deal_status: str, txid_confirmed: bool) -> bool:
    if str(deal_status or "").strip().upper() != "PAID" or txid_confirmed is not True or not re.fullmatch(r"0x[a-fA-F0-9]{64}", str(txid or "").strip()):
        return False
    webhook = (_env("DISCORD_BOSS_WEBHOOK") or _env("DEAL_LOCK_WEBHOOK") or
               _env("BOSS_DISCORD_WEBHOOK") or _env("DISCORD_WEBHOOK_URL"))
    if not webhook: return False
    content = ("@everyone 🔥 BOSS PAYMENT ALERT! 🔥\n"
        f"💰 Amount: ${amount:,.2f} USD (USDT BEP-20)\n"
        f"🏢 Client: {_discord_safe(inquiry.get('business_name') or 'Not supplied', 120)}\n"
        f"📧 Email: {mask_email(inquiry.get('client_email', ''))}\n"
        f"🔗 TxID: {_discord_safe(txid or 'Not supplied', 180)}\n"
        f"📋 Scope: {_discord_safe(inquiry.get('project_tier') or 'Custom scope', 160)}\n"
        "✅ Status: PAYMENT CONFIRMED — Starting Delivery")
    try:
        _request_json(webhook, method="POST", payload={"content": content, "allowed_mentions": {"parse": ["everyone"]}}, timeout=10)
        return True
    except PaymentRequestError: return False


def send_mx_pending_alert(inquiry: dict, reason: str) -> bool:
    """Notify the operator that a qualified inquiry needs alternative contact review."""
    webhook = (_env('DISCORD_BOSS_WEBHOOK') or _env('DEAL_LOCK_WEBHOOK') or
               _env('BOSS_DISCORD_WEBHOOK') or _env('DISCORD_WEBHOOK_URL'))
    if not webhook: return False
    content = ('⚠️ MX_PENDING — manual contact review required\\n'
        f"Inquiry ID: {_discord_safe(str(inquiry.get('id') or 'Not supplied'), 80)}\\n"
        f"Business: {_discord_safe(str(inquiry.get('business_name') or 'Not supplied'), 120)}\\n"
        f"Email: {mask_email(str(inquiry.get('client_email') or ''))}\\n"
        f"Project tier: {_discord_safe(str(inquiry.get('project_tier') or 'Not supplied'), 100)}\\n"
        f"Reason: {_discord_safe(reason, 300)}")
    try:
        _request_json(webhook, method='POST', payload={'content': content, 'allowed_mentions': {'parse': []}}, timeout=10)
        return True
    except PaymentRequestError:
        return False

def record_alert_result(invoice_id: str, delivered: bool) -> None:
    supabase_request("portfolio_payment_events", method="PATCH", params={"invoice_id": f"eq.{invoice_id}"},
        payload={"discord_alert_status": "SENT" if delivered else "FAILED", "discord_alert_attempted_at": datetime.now(timezone.utc).isoformat()},
        prefer="return=minimal")
