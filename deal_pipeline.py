"""Inbound portfolio inquiry proposal pipeline; quota-aligned and fail-closed."""
from __future__ import annotations

import json
import os
import re

from email_policy import attempt_quota_snapshot, available_run_slots
from payment_service import (
    PaymentConfigurationError,
    PaymentRequestError,
    send_client_email,
    supabase_request,
)

PROPOSAL_SUBJECT = "Ummehiba Enterprises — Project Scope Review"
PERMANENT_RECIPIENT_ERRORS = (
    "invalid recipient",
    "suppression list",
    "recipient is on central crm suppression list",
)
MX_ERRORS = ("no valid dns mx route", "no mx records")
RECOGNIZED_PROJECT_TIERS = {"Enterprise Workflow Automation", "AI Agent & Autonomous Bot Suite", "Full-Stack Next.js App", "Custom Enterprise Modernization", "Rapid MVP & Performance Architecture", "Full-Stack Scalable Web Platform", "Custom / Enterprise", "Enterprise", "Custom"}
EMAIL_SYNTAX = re.compile(r"^[^@\s]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,63}$")
OPT_OUT_ERRORS = (
    "suppression list",
    "recipient is on central crm suppression list",
    "recipient has opted out",
    "recipient opted out",
    "unsubscribe request",
    "opted out",
)


def _is_env_true(key: str, default: str = "false") -> bool:
    """Parse workflow boolean flags without relying on truthy string values."""
    return os.getenv(key, default).strip().lower() in {"true", "1", "yes"}


def _safe_email_field(value: object, limit: int) -> str:
    """Remove phone numbers and messaging links from customer-provided copy."""
    text = str(value or "").strip()[:limit]
    text = re.sub(
        r"https?://(?:www\.)?(?:wa\.me|api\.whatsapp\.com|chat\.whatsapp\.com)/\S*",
        "[contact link omitted]",
        text,
        flags=re.IGNORECASE,
    )
    # Strip international/national phone-like sequences with at least 8 digits.
    text = re.sub(r"(?<!\w)(?:\+?\d[\d().\s-]{6,}\d)(?!\w)",
                  "[phone omitted]", text)
    text = re.sub(r"whats?app", "[messaging omitted]", text, flags=re.IGNORECASE)
    return text


def _masked_email(value: object) -> str:
    """Keep logs useful without exposing a customer's complete email address."""
    address = str(value or "").strip()
    if "@" not in address:
        return "[invalid-or-missing]"
    local, domain = address.rsplit("@", 1)
    return f"{(local[:1] or '*')}***@{domain[:120]}"


def build_scope_proposal(inquiry: dict) -> tuple[str, str]:
    business = _safe_email_field(inquiry.get("business_name") or "your business", 120)
    tier = _safe_email_field(inquiry.get("project_tier") or "Custom / Enterprise", 80)
    brief = _safe_email_field(inquiry.get("project_brief") or "", 3000)
    if not brief:
        raise ValueError("Inquiry is missing its project brief")
    body = (
        f"Hello {business} team.\n\n"
        "Thank you for contacting Ummehiba Enterprises. We have reviewed the initial project brief "
        "and are preparing the detailed scope, delivery milestones and commercial proposal.\n\n"
        f"Requested scope: {tier}\nYour brief:\n{brief}\n\n"
        "A member of our team will confirm the deliverables, timeline and written quotation before "
        "any contract or invoice is issued. No payment is due at this review stage.\n\n"
        "Kind regards,\nUmmehiba Enterprises"
    )
    # The transport layer appends the canonical sender, London address and STOP footer.
    return PROPOSAL_SUBJECT, body


def _set_claim_status(inquiry_id: str, status: str, notes: str | None = None, expected_status: str = "SCOPE_REVIEW") -> bool:
    """Change only a row still owned by this pipeline claim."""
    updated = supabase_request(
        "portfolio_inquiries",
        method="PATCH",
        params={"id": f"eq.{inquiry_id}", "deal_status": f"eq.{expected_status}"},
        payload={"deal_status": status, **({"deal_notes": notes} if notes is not None else {})},
        prefer="return=representation",
    )
    return bool(updated)



def _valid_inquiry(inquiry: dict) -> tuple[bool, str]:
    email = str(inquiry.get('client_email') or '').strip()
    if not EMAIL_SYNTAX.fullmatch(email): return False, 'Invalid email syntax'
    if not str(inquiry.get('project_brief') or '').strip(): return False, 'Project brief is required'
    if str(inquiry.get('project_tier') or '').strip().casefold() not in {tier.casefold() for tier in RECOGNIZED_PROJECT_TIERS}: return False, 'Unrecognized project tier'
    return True, ''

def _release_claim(inquiry_id: str) -> bool:
    """Return a retryable inquiry to NEW_LEAD and report release failures."""
    try:
        return _set_claim_status(inquiry_id, "NEW_LEAD")
    except Exception as exc:
        print(
            f"[INBOUND PIPELINE ERROR] Failed releasing inquiry id={inquiry_id}: "
            f"{type(exc).__name__}: {exc}"
        )
        return False


def _log_inquiry_error(inquiry: dict, exc: Exception, stage: str) -> None:
    inquiry_id = str(inquiry.get("id") or "[missing]")
    email = _masked_email(inquiry.get("client_email"))
    print(
        f"[INBOUND PIPELINE ERROR] Failed processing inquiry id={inquiry_id} "
        f"client_email={email} stage={stage}: {type(exc).__name__}: {exc}"
    )


def process_new_inquiries(limit: int = 10) -> dict:
    if not _is_env_true("DEAL_PIPELINE_ENABLED"):
        return {"processed": 0, "failed": 0, "invalid": 0, "opted_out": 0, "mx_pending": 0, "mx_alerts_sent": 0,
                "claimed": 0, "released": 0, "message_ids": [],
                "skipped": "DEAL_PIPELINE_ENABLED is not true"}
    if not 1 <= int(limit) <= 50:
        raise ValueError("limit must be between 1 and 50")

    rows = supabase_request(
        "portfolio_inquiries",
        params={
            "deal_status": "eq.NEW_LEAD",
            "select": "id,business_name,client_email,project_tier,project_brief,deal_status",
            "order": "created_at.asc",
            "limit": str(min(int(limit), 2)),
        },
    )
    if _is_env_true("DEAL_PIPELINE_TEST_MODE") or _is_env_true("DRY_RUN"):
        return {"processed": 0, "failed": 0, "invalid": 0, "opted_out": 0,
                "claimed": 0, "released": 0, "message_ids": [],
                "available_slots": 2, "dry_run": True,
                "eligible": len(rows) if isinstance(rows, list) else 0}
    if not isinstance(rows, list) or not rows:
        return {"processed": 0, "failed": 0, "invalid": 0, "opted_out": 0,
                "claimed": 0, "released": 0, "message_ids": [], "available_slots": 0}

    slots = min(2, available_run_slots())
    try:
        quota = attempt_quota_snapshot()
        print(
            f"[EMAIL QUOTA] 24h Rolling: {quota['attempts_last_24h']} live sent/attempting, "
            f"{quota['excluded_attempts_last_24h']} simulated/rejected excluded | "
            f"Cap: {quota['rolling_limit']} | Remaining: {quota['rolling_remaining']}"
        )
    except Exception as exc:
        # Quota enforcement remains fail-closed in available_run_slots(); diagnostics
        # must not break legacy callers or test doubles that only patch that gate.
        print(f"[EMAIL QUOTA] Detailed status breakdown unavailable: {type(exc).__name__}")
    result = {
        "processed": 0, "failed": 0, "invalid": 0, "opted_out": 0,
        "claimed": 0, "released": 0, "message_ids": [], "available_slots": slots,
    }
    if slots <= 0:
        result["skipped"] = "No shared per-run or rolling quota remains"
        return result

    for inquiry in rows[:slots]:
        inquiry_id = str(inquiry.get("id") or "")
        if not inquiry_id:
            result["failed"] += 1
            print("[INBOUND PIPELINE ERROR] Inquiry without id skipped: ValueError: missing inquiry id")
            continue

        valid, validation_reason = _valid_inquiry(inquiry)
        if not valid:
            try:
                if _set_claim_status(inquiry_id, 'INVALID_LEAD', validation_reason): result['invalid'] += 1
                else: result['failed'] += 1
            except Exception as exc:
                result['failed'] += 1
                _log_inquiry_error(inquiry, exc, 'validate_inquiry')
            continue

        # MX is queried only inside send_client_email at outbound dispatch.
        try:
            claimed = supabase_request(
                "portfolio_inquiries",
                method="PATCH",
                params={"id": f"eq.{inquiry_id}", "deal_status": "eq.NEW_LEAD"},
                payload={"deal_status": "SCOPE_REVIEW"},
                prefer="return=representation",
            )
        except Exception as exc:
            result["failed"] += 1
            _log_inquiry_error(inquiry, exc, "claim")
            continue
        if not claimed:
            continue

        result["claimed"] += 1
        stage = "draft"
        mail_accepted = False
        try:
            subject, body = build_scope_proposal(inquiry)
            stage = "smtp_dispatch"
            message_id = send_client_email(
                str(inquiry.get("client_email") or ""), subject, body
            )
            mail_accepted = True
            stage = "supabase_status_update"
            if not _set_claim_status(inquiry_id, "PROPOSAL_SENT"):
                raise PaymentRequestError(
                    "Supabase did not confirm PROPOSAL_SENT status update after SMTP accepted the message"
                )
            result["processed"] += 1
            result["message_ids"].append(message_id or "not-returned-by-smtp-library")
        except Exception as exc:
            _log_inquiry_error(inquiry, exc, stage)

            # Once SMTP accepts a message, keep SCOPE_REVIEW for reconciliation:
            # releasing it could send a duplicate proposal on the next run.
            if mail_accepted:
                result["failed"] += 1
                print(
                    f"[INBOUND PIPELINE] Inquiry id={inquiry_id} remains in "
                    "SCOPE_REVIEW for manual reconciliation; SMTP accepted the message."
                )
                continue

            message = str(exc).lower()
            if any(marker in message for marker in MX_ERRORS):
                note = 'Outbound email deferred: no valid recipient MX route. Inquiry passed syntax, brief and tier qualification; manual alternative-contact review required.'
                try:
                    if _set_claim_status(inquiry_id, 'MX_PENDING', note):
                        result['mx_pending'] = result.get('mx_pending', 0) + 1
                        from payment_service import send_mx_pending_alert
                        if send_mx_pending_alert(inquiry, note): result['mx_alerts_sent'] = result.get('mx_alerts_sent', 0) + 1
                        else: print(f'[INBOUND PIPELINE WARNING] MX_PENDING Discord alert not confirmed for inquiry id={inquiry_id}')
                    else: result['failed'] += 1
                except Exception as status_exc:
                    result['failed'] += 1
                    _log_inquiry_error(inquiry, status_exc, 'mark_mx_pending')
                continue
            permanent = isinstance(exc, ValueError) or any(
                marker in message for marker in PERMANENT_RECIPIENT_ERRORS
            )
            if permanent:
                target_status = (
                    "OPTED_OUT"
                    if any(marker in message for marker in OPT_OUT_ERRORS)
                    else "INVALID_LEAD"
                )
                counter = "opted_out" if target_status == "OPTED_OUT" else "invalid"
                stage_name = "mark_opted_out" if target_status == "OPTED_OUT" else "mark_invalid_lead"
                try:
                    if _set_claim_status(inquiry_id, target_status):
                        result[counter] += 1
                        print(
                            f"[INBOUND PIPELINE] Inquiry id={inquiry_id} "
                            f"handled as {target_status}: {exc}"
                        )
                    else:
                        result["failed"] += 1
                        print(
                            f"[INBOUND PIPELINE ERROR] Inquiry id={inquiry_id} could not be "
                            f"marked {target_status}; claim retained for review."
                        )
                except Exception as status_exc:
                    result["failed"] += 1
                    _log_inquiry_error(inquiry, status_exc, stage_name)
                continue

            result["failed"] += 1
            if _release_claim(inquiry_id):
                result["released"] += 1
            else:
                print(
                    f"[INBOUND PIPELINE] Inquiry id={inquiry_id} remains in "
                    "SCOPE_REVIEW because claim release could not be confirmed."
                )

    return result


def main() -> int:
    result = process_new_inquiries()
    print("[DEAL PIPELINE] " + json.dumps(result, sort_keys=True))
    print(
        f"[DEAL PIPELINE] Processed Supabase inquiries: {result['processed']}; "
        f"failed: {result['failed']}; invalid: {result.get('invalid', 0)}; "
        f"opted_out: {result.get('opted_out', 0)}; claimed: {result['claimed']}; "
        f"released: {result['released']}"
    )
    github_env = os.getenv("GITHUB_ENV")
    if github_env:
        with open(github_env, "a", encoding="utf-8") as stream:
            stream.write("INBOUND_INQUIRIES_PROCESSED=" + str(result["processed"]) + "\n")
            stream.write("INBOUND_INQUIRIES_FAILED=" + str(result["failed"]) + "\n")
            stream.write("INBOUND_INQUIRIES_INVALID=" + str(result.get("invalid", 0)) + "\n")
            stream.write("INBOUND_INQUIRIES_OPTED_OUT=" + str(result.get("opted_out", 0)) + "\n")
            stream.write("INBOUND_INQUIRIES_RELEASED=" + str(result["released"]) + "\n")
    return 1 if result["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
