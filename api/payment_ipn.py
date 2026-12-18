"""Public NOWPayments callback; every state change requires a valid HMAC signature."""
from __future__ import annotations
import hashlib, json, logging, os, re
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler
from payment_service import PaymentConfigurationError, PaymentRequestError, record_alert_result, send_payment_red_alert, supabase_request, verify_nowpayments_signature

def process_verified_ipn(payload: dict, raw: bytes) -> dict:
    invoice_id = str(payload.get("invoice_id") or "").strip()
    status = str(payload.get("payment_status") or "").lower()
    currency = str(payload.get("pay_currency") or "").lower()
    price_currency = str(payload.get("price_currency") or "").lower()
    if not invoice_id or status not in {"finished", "confirmed"}:
        return {"status": "ignored"}
    if currency != "usdtbsc" or price_currency != "usd":
        raise ValueError("Unexpected payment currency")
    try: paid_amount = Decimal(str(payload.get("price_amount")))
    except (InvalidOperation, TypeError, ValueError) as exc: raise ValueError("Invalid payment amount") from exc
    if not paid_amount.is_finite() or paid_amount <= 0: raise ValueError("Invalid payment amount")
    txid = str(payload.get("payin_hash") or payload.get("payment_txid") or "").strip()
    if not re.fullmatch(r"0x[a-fA-F0-9]{64}", txid):
        logging.warning("Rejected: Confirmed payment missing valid blockchain TxID.")
        raise ValueError("Confirmed payment missing valid blockchain TxID")
    result = supabase_request("confirm_portfolio_payment", method="POST", rpc=True, payload={
        "p_invoice_id": invoice_id, "p_order_id": str(payload.get("order_id") or ""), "p_payment_txid": txid,
        "p_event_hash": hashlib.sha256(raw).hexdigest(),
        "p_paid_amount_usd": str(paid_amount), "p_pay_currency": currency})
    if isinstance(result, list): result = result[0] if result else {}
    if not isinstance(result, dict) or not result.get("confirmed"):
        return {"status": "duplicate_or_not_pending"}
    inquiry = {"business_name": result.get("business_name"), "client_email": result.get("client_email"),
        "project_tier": result.get("project_tier")}
    delivered = send_payment_red_alert(
        inquiry, Decimal(str(result["approved_amount_usd"])), txid,
        deal_status="PAID", txid_confirmed=True,
    )
    record_alert_result(invoice_id, delivered)
    return {"status": "payment_confirmed", "alert_sent": delivered}

def _response(handler, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 65536: return _response(self, 413, {"error": "Invalid callback size"})
            raw = self.rfile.read(length)
            secret = os.getenv("NOWPAYMENTS_IPN_SECRET", "").strip()
            if not secret or not verify_nowpayments_signature(raw, self.headers.get("x-nowpayments-sig", ""), secret):
                return _response(self, 401, {"error": "Invalid IPN signature"})
            payload = json.loads(raw.decode("utf-8"))
            return _response(self, 200, process_verified_ipn(payload, raw))
        except ValueError as exc:
            return _response(self, 400, {"error": str(exc)})
        except (PaymentConfigurationError, PaymentRequestError):
            return _response(self, 503, {"error": "Payment verification service unavailable"})
        except Exception:
            return _response(self, 500, {"error": "IPN processing failed"})
