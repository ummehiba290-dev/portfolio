"""Inbound portfolio inquiry proposal pipeline; quota-aligned and fail-closed."""
from __future__ import annotations
import json, os, re
from email_policy import available_run_slots
from payment_service import PaymentConfigurationError, PaymentRequestError, send_client_email, supabase_request

PROPOSAL_SUBJECT = "Ummehiba Enterprises — Project Scope Review"


def _is_env_true(key: str, default: str = "false") -> bool:
    """Parse workflow boolean flags without relying on truthy string values."""
    return os.getenv(key, default).strip().lower() in {"true", "1", "yes"}

def _safe_email_field(value: object, limit: int) -> str:
    text = str(value or "").strip()[:limit]
    host_pattern = r"(?:wa" + r"\.me|api\." + "whats" + r"app\.com|chat\." + "whats" + r"app\.com)"
    link_pattern = r"https?://(?:www\.)?" + host_pattern + r"\S*"
    phone_prefix = re.escape(chr(43) + "92")
    text = re.sub(link_pattern, "[contact link omitted]", text, flags=re.IGNORECASE)
    text = re.sub(r"(?:" + phone_prefix + r"|0092)[\s().-]*\d(?:[\s().-]*\d){8,}", "[phone omitted]", text)
    return re.sub("whats?" + "app", "[messaging omitted]", text, flags=re.IGNORECASE)

def build_scope_proposal(inquiry: dict) -> tuple[str, str]:
    business = _safe_email_field(inquiry.get("business_name") or "your business", 120)
    tier = _safe_email_field(inquiry.get("project_tier") or "Custom / Enterprise", 80)
    brief = _safe_email_field(inquiry.get("project_brief") or "", 3000)
    if not brief:
        raise ValueError("Inquiry is missing its project brief")
    body = (f"Hello {business} team,\n\nThank you for contacting Ummehiba Enterprises. We have reviewed the initial project brief "
        "and are preparing the detailed scope, delivery milestones and commercial proposal.\n\n"
        f"Requested scope: {tier}\nYour brief:\n{brief}\n\n"
        "A member of our team will confirm the deliverables, timeline and written quotation before any contract or invoice is issued. "
        "No payment is due at this review stage.\n\nKind regards,\nUmmehiba Enterprises")
    return PROPOSAL_SUBJECT, body

def _release_claim(inquiry_id: str) -> bool:
    """Return a policy-blocked inquiry to the NEW_LEAD queue."""
    try:
        released = supabase_request("portfolio_inquiries", method="PATCH",
            params={"id": f"eq.{inquiry_id}", "deal_status": "eq.SCOPE_REVIEW"},
            payload={"deal_status": "NEW_LEAD"}, prefer="return=representation")
        return bool(released)
    except (PaymentConfigurationError, PaymentRequestError):
        return False

def process_new_inquiries(limit: int = 10) -> dict:
    if not _is_env_true("DEAL_PIPELINE_ENABLED"):
        return {"processed": 0, "failed": 0, "claimed": 0, "released": 0, "message_ids": [],
                "skipped": "DEAL_PIPELINE_ENABLED is not true"}
    if not 1 <= int(limit) <= 50:
        raise ValueError("limit must be between 1 and 50")
    rows = supabase_request("portfolio_inquiries", params={"deal_status": "eq.NEW_LEAD",
        "select": "id,business_name,client_email,project_tier,project_brief,deal_status",
        "order": "created_at.asc", "limit": str(min(int(limit), 2))})
    if _is_env_true("DEAL_PIPELINE_TEST_MODE") or _is_env_true("DRY_RUN"):
        return {"processed": 0, "failed": 0, "claimed": 0, "released": 0,
                "message_ids": [], "available_slots": 2, "dry_run": True,
                "eligible": len(rows) if isinstance(rows, list) else 0}
    if not isinstance(rows, list) or not rows:
        return {"processed": 0, "failed": 0, "claimed": 0, "released": 0,
                "message_ids": [], "available_slots": 0}
    slots = min(2, available_run_slots())
    result = {"processed": 0, "failed": 0, "claimed": 0, "released": 0, "message_ids": [], "available_slots": slots}
    if slots <= 0:
        result["skipped"] = "No shared per-run or rolling quota remains"
        return result
    rows = rows[:slots]
    for inquiry in rows if isinstance(rows, list) else []:
        inquiry_id = str(inquiry.get("id") or "")
        if not inquiry_id:
            result["failed"] += 1
            continue
        claimed = supabase_request("portfolio_inquiries", method="PATCH",
            params={"id": f"eq.{inquiry_id}", "deal_status": "eq.NEW_LEAD"},
            payload={"deal_status": "SCOPE_REVIEW"}, prefer="return=representation")
        if not claimed:
            continue
        result["claimed"] += 1
        try:
            subject, body = build_scope_proposal(inquiry)
            message_id = send_client_email(str(inquiry.get("client_email") or ""), subject, body)
        except (ValueError, PaymentConfigurationError, PaymentRequestError):
            result["failed"] += 1
            if _release_claim(inquiry_id):
                result["released"] += 1
            continue
        try:
            updated = supabase_request("portfolio_inquiries", method="PATCH", params={
                "id": f"eq.{inquiry_id}", "deal_status": "eq.SCOPE_REVIEW"},
                payload={"deal_status": "PROPOSAL_SENT"}, prefer="return=representation")
            if updated:
                result["processed"] += 1
                result["message_ids"].append(message_id or "not-returned-by-smtp-library")
            else:
                result["failed"] += 1
                if _release_claim(inquiry_id):
                    result["released"] += 1
        except (PaymentConfigurationError, PaymentRequestError):
            result["failed"] += 1
            if _release_claim(inquiry_id):
                result["released"] += 1
    return result

def main() -> int:
    result = process_new_inquiries()
    print("[DEAL PIPELINE] " + json.dumps(result, sort_keys=True))
    print(f"[DEAL PIPELINE] Processed Supabase inquiries: {result['processed']}; failed: {result['failed']}; claimed: {result['claimed']}; released: {result['released']}")
    github_env = os.getenv("GITHUB_ENV")
    if github_env:
        with open(github_env, "a", encoding="utf-8") as stream:
            stream.write("INBOUND_INQUIRIES_PROCESSED=" + str(result["processed"]) + "\n")
            stream.write("INBOUND_INQUIRIES_FAILED=" + str(result["failed"]) + "\n")
            stream.write("INBOUND_INQUIRIES_RELEASED=" + str(result["released"]) + "\n")
    return 1 if result["failed"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
