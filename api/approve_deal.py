"""Authenticated human approval endpoint exposed as POST /api/approve-deal."""
from __future__ import annotations
import hmac, json, os, re
from http.server import BaseHTTPRequestHandler
from crypto_checkout import create_invoice, InvoiceCreationError, InvoiceConfigurationError, DEFAULT_IPN_CALLBACK_URL
from payment_service import PaymentConfigurationError, PaymentRequestError, get_inquiry_by_id, parse_positive_usd, send_client_email, supabase_request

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
        token = os.getenv("DEAL_APPROVAL_TOKEN", "").strip()
        if not token or not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + token):
            return _response(self, 401, {"error": "Unauthorized"})
        inquiry_id = ""
        claimed = False
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 16384: return _response(self, 413, {"error": "Invalid request size"})
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            inquiry_id = str(data.get("inquiry_id", "")).strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", inquiry_id):
                return _response(self, 400, {"error": "Invalid inquiry_id"})
            amount = parse_positive_usd(data.get("approved_amount_usd"))
            callback = os.getenv("NOWPAYMENTS_IPN_CALLBACK_URL", "").strip() or DEFAULT_IPN_CALLBACK_URL
            if not callback.startswith("https://"):
                raise PaymentConfigurationError("NOWPAYMENTS_IPN_CALLBACK_URL must be HTTPS")
            inquiry = get_inquiry_by_id(inquiry_id)
            if not inquiry: return _response(self, 404, {"error": "Inquiry not found"})
            if inquiry.get("deal_status") != "PROPOSAL_SENT" or inquiry.get("invoice_id"):
                return _response(self, 409, {"error": "Inquiry is not eligible for invoice approval"})
            claimed_rows = supabase_request("portfolio_inquiries", method="PATCH",
                params={"id": "eq." + inquiry_id, "deal_status": "eq.PROPOSAL_SENT", "invoice_id": "is.null"},
                payload={"deal_status": "SCOPE_REVIEW", "approved_amount_usd": str(amount)}, prefer="return=representation")
            if not claimed_rows: return _response(self, 409, {"error": "Deal approval is already being processed"})
            claimed = True
            try:
                invoice = create_invoice(amount, order_id=inquiry_id,
                    order_description=f"Ummehiba approved scope — {inquiry.get('project_tier', 'Custom')}",
                    ipn_callback_url=callback)
            except (InvoiceCreationError, InvoiceConfigurationError, PaymentConfigurationError, PaymentRequestError):
                supabase_request("portfolio_inquiries", method="PATCH",
                    params={"id": "eq." + inquiry_id, "deal_status": "eq.SCOPE_REVIEW", "invoice_id": "is.null"},
                    payload={"deal_status": "PROPOSAL_SENT", "approved_amount_usd": None}, prefer="return=minimal")
                claimed = False
                raise
            invoice_id, invoice_url = str(invoice["id"]), str(invoice["invoice_url"])
            stored = supabase_request("portfolio_inquiries", method="PATCH",
                params={"id": "eq." + inquiry_id, "deal_status": "eq.SCOPE_REVIEW", "invoice_id": "is.null"},
                payload={"invoice_id": invoice_id, "invoice_url": invoice_url, "deal_status": "PAYMENT_PENDING"},
                prefer="return=representation")
            if not stored:
                return _response(self, 409, {"error": "Invoice created but persistence failed; operator reconciliation required",
                    "invoice_id": invoice_id, "invoice_url": invoice_url})
            try:
                send_client_email(str(inquiry.get("client_email") or ""), "Ummehiba Enterprises — Approved Project Invoice",
                    "Hello " + str(inquiry.get("business_name") or "there") + ",\n\n"
                    "Your project scope has been approved and the hosted invoice is ready.\n"
                    "Approved amount: USD " + format(amount, ",.2f") + ".\n"
                    "Payment method: USDT on BNB Smart Chain (BEP-20).\n"
                    "Secure payment link: " + invoice_url + "\n\n"
                    "Delivery begins after payment is confirmed by the payment provider. Reply to this email if you need assistance.")
            except (ValueError, PaymentConfigurationError, PaymentRequestError):
                return _response(self, 502, {"status": "PAYMENT_PENDING", "invoice_id": invoice_id,
                    "invoice_url": invoice_url, "warning": "Invoice stored; client email delivery failed and requires operator follow-up"})
            return _response(self, 200, {"status": "PAYMENT_PENDING", "invoice_id": invoice_id, "invoice_url": invoice_url})
        except (ValueError, PaymentConfigurationError, PaymentRequestError, InvoiceCreationError, InvoiceConfigurationError) as exc:
            return _response(self, 400, {"error": str(exc)})
        except Exception:
            return _response(self, 500, {"error": "Invoice approval failed; check server-side logs"})
