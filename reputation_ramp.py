"""Conservative, evidence-based daily email caps for the agency sender.

The policy uses rolling 30-day SMTP outcomes already recorded in the encrypted CRM.
The normal rolling 24-hour cap is 24 first-contact attempts. If observed bounce or
opt-out rates exceed the safety thresholds, the sender automatically falls back to
a 6-attempt protective cap. Gmail Postmaster/complaint telemetry is not integrated.
"""
from datetime import datetime, timezone, timedelta

BASE_DAILY_CAP = 24
PROTECTIVE_DAILY_CAP = 6
MAX_AUTOMATIC_DAILY_CAP = 24
RAMP_TIERS = (6, 12, 18, 24)


PROBATION_DAILY_CAP = 12


def record_probation_run(probation_state, run_id, bounce_count=0):
    """Persist two clean completed runs before promotion; bounce resets probation."""
    state = probation_state if isinstance(probation_state, dict) else {}
    run_id = str(run_id or "local")
    if state.get("last_run_id") == run_id:
        return state
    if int(bounce_count or 0) > 0:
        state["phase"] = 1
        state["consecutive_clean_runs"] = 0
        state["last_bounce_run_id"] = run_id
    else:
        state["consecutive_clean_runs"] = min(2, int(state.get("consecutive_clean_runs", 0) or 0) + 1)
        if state["consecutive_clean_runs"] >= 2:
            state["phase"] = 2
    state["last_run_id"] = run_id
    return state


def _parse_timestamp(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _is_verified_campaign_bounce(item, now=None):
    """Count only a DSN tied to the exact sent campaign Message-ID and a recent send."""
    if not isinstance(item, dict) or item.get("status") != "BOUNCED":
        return False
    message_id = str(item.get("message_id", "")).strip()
    if not message_id or str(item.get("bounce_original_message_id", "")).strip() != message_id:
        return False
    sent_at, bounced_at, received_at = (
        _parse_timestamp(item.get(key)) for key in ("sent_at", "bounced_at", "bounce_received_at")
    )
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now = now.astimezone(timezone.utc)
    if not sent_at or not bounced_at or not received_at:
        return False
    if sent_at > now + timedelta(minutes=5) or bounced_at > now + timedelta(minutes=5):
        return False
    if now - sent_at > timedelta(hours=24):
        return False
    if received_at < sent_at - timedelta(minutes=5) or received_at - sent_at > timedelta(hours=24):
        return False
    return abs((bounced_at - received_at).total_seconds()) <= 300


def reconcile_ghost_bounces(outreach_attempts, leads, now=None, crm_state=None):
    """Flag unverified bounce records for review without clearing suppression.

    Missing/incomplete DSN evidence is not proof of a false bounce. Preserve the
    BOUNCED state and all recipient/domain suppression until an operator verifies
    the underlying delivery-status notification.
    """
    now = now or datetime.now(timezone.utc)
    state = crm_state if isinstance(crm_state, dict) else {}
    suppression = state.setdefault("suppression_list", [])
    suppression_values = {str(value).strip().lower() for value in suppression if str(value).strip()}
    records = state.setdefault("bounce_suppression_records", [])
    known_records = {
        (str(item.get("email", "")).strip().lower(), str(item.get("domain", "")).strip().lower())
        for item in records if isinstance(item, dict)
    }
    pending = 0
    newly_suppressed = 0
    for attempt in outreach_attempts or []:
        if not isinstance(attempt, dict) or str(attempt.get("status", "")).upper() != "BOUNCED":
            continue
        email = str(attempt.get("email", "")).strip().lower()
        domain = str(attempt.get("domain", "")).strip().lower().removeprefix("www.")
        if email and email.count("@") == 1 and not any(ch.isspace() for ch in email):
            if email not in suppression_values:
                suppression.append(email)
                suppression_values.add(email)
                newly_suppressed += 1
            attempt["bounce_suppression_status"] = "BOUNCED_SUPPRESSED"
            attempt["bounce_recipient_domain"] = domain or email.rsplit("@", 1)[-1]
            key = (email, domain or email.rsplit("@", 1)[-1])
            if key not in known_records:
                records.append({
                    "email": email,
                    "domain": key[1],
                    "status": "BOUNCED_SUPPRESSED",
                    "source": "encrypted_crm_bounce_ledger",
                    "recorded_at": now.isoformat(),
                })
                known_records.add(key)
            for lead in leads or []:
                if isinstance(lead, dict) and str(lead.get("email", "")).strip().lower() == email:
                    lead.update({
                        "status": "BOUNCED_SUPPRESSED",
                        "is_eligible": False,
                        "outreach_ready": False,
                        "dispatch_status": "SUPPRESSED",
                        "suppression_reason": "Recipient isolated from encrypted CRM bounce ledger",
                    })
        if _is_verified_campaign_bounce(attempt, now):
            attempt["bounce_audit_status"] = "VERIFIED_DSN"
        else:
            attempt["bounce_audit_status"] = "UNVERIFIED_PENDING_REVIEW"
            attempt["bounce_audit_checked_at"] = now.isoformat()
            pending += 1
    state["bounce_suppressed_this_cycle"] = newly_suppressed
    state["suppression_list"] = suppression
    # Unverified bounce evidence remains auditable and continues to be excluded
    # from sender-quality math. The recipient is isolated; healthy recipients
    # are not globally blocked by this historical record.
    return pending


def evaluate_email_ramp(outreach_attempts, leads, now=None, probation_state=None, current_bounce_count=0):
    """Return cap, stage and observed quality metrics from the last 30 days."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    cutoff = now.astimezone(timezone.utc) - timedelta(days=30)

    recent = []
    for item in outreach_attempts or []:
        if not isinstance(item, dict):
            continue
        attempted_at = _parse_timestamp(item.get("attempted_at") or item.get("sent_at"))
        if attempted_at and cutoff <= attempted_at <= now.astimezone(timezone.utc):
            recent.append(item)

    sent = [item for item in recent if item.get("status") == "SENT" or _is_verified_campaign_bounce(item, now)]
    bounced = sum(1 for item in sent if _is_verified_campaign_bounce(item, now))
    opted_out = sum(1 for lead in (leads or []) if isinstance(lead, dict)
                    and lead.get("status") == "OPTED_OUT"
                    and (_parse_timestamp(lead.get("last_updated")) or cutoff) >= cutoff)
    sent_count = len(sent)
    bounce_rate = bounced / sent_count if sent_count else 0.0
    opt_out_rate = opted_out / sent_count if sent_count else 0.0

    # Progressive sender warm-up is based on the age of the first confirmed
    # SMTP acceptance; attempts are never erased to advance a stage.
    first_sent_at = min(
        (
            stamp for item in (outreach_attempts or [])
            if isinstance(item, dict)
            and (item.get("status") == "SENT" or _is_verified_campaign_bounce(item, now))
            for stamp in [_parse_timestamp(item.get("sent_at") or item.get("attempted_at"))]
            if stamp is not None and stamp <= now.astimezone(timezone.utc)
        ),
        default=None,
    )
    age_hours = max(0.0, (now.astimezone(timezone.utc) - first_sent_at).total_seconds() / 3600) if first_sent_at else 0.0
    ramp_day = min(4, int(age_hours // 24) + 1)
    staged_cap = RAMP_TIERS[ramp_day - 1]

    # Approved probation: begin at 12/day, promote only after two complete clean
    # workflow runs, and return to 12/day on any newly correlated campaign bounce.
    probation = probation_state if isinstance(probation_state, dict) else {}
    phase = 2 if (
        int(probation.get("phase", 1) or 1) >= 2
        and int(probation.get("consecutive_clean_runs", 0) or 0) >= 2
        and int(current_bounce_count or 0) == 0
    ) else 1
    probation_cap = MAX_AUTOMATIC_DAILY_CAP if phase == 2 else PROBATION_DAILY_CAP
    # Existing opt-out guard remains stricter; bounce fallback itself is 12/day.
    opt_out_ok = opt_out_rate <= 0.01
    quality_ok = bounce_rate <= 0.02 and opt_out_ok
    cap = min(probation_cap, PROTECTIVE_DAILY_CAP) if not opt_out_ok else probation_cap
    stage = ("deliverability_guard_6" if not opt_out_ok else
             "probation_24_after_2_clean_runs" if phase == 2 else "probation_12")

    return {
        "daily_cap": min(cap, MAX_AUTOMATIC_DAILY_CAP),
        "probation_phase": phase,
        "consecutive_clean_runs": int(probation.get("consecutive_clean_runs", 0) or 0),
        "ramp_day": ramp_day,
        "ramp_age_hours": round(age_hours, 2),
        "stage": stage,
        "sent_30d": sent_count,
        "bounced_30d": bounced,
        "opted_out_30d": opted_out,
        "bounce_rate": round(bounce_rate, 4),
        "opt_out_rate": round(opt_out_rate, 4),
        "quality_ok": quality_ok,
        "automatic_ceiling": MAX_AUTOMATIC_DAILY_CAP,
        "note": "Probation cap 12/day; auto-promote to 24 after two completed zero-bounce runs; any new bounce returns to 12. Opt-out safety guard remains 6/day.",
    }


LIVE_QUOTA_STATUSES = {"SENT", "DELIVERED", "ATTEMPTING", "PENDING_SMTP"}
EXCLUDED_QUOTA_STATUSES = {
    "SIMULATED", "MOCK", "MOCK_SENT", "REJECTED", "INVALID",
    "DNS_FAILED", "POLICY_BLOCKED", "CANCELLED",
}


def consumes_live_quota(item):
    """Unknown/ambiguous outcomes count conservatively; only explicit non-live states are excluded."""
    if not isinstance(item, dict):
        return False
    status = str(item.get("status") or "").strip().upper()
    return status not in EXCLUDED_QUOTA_STATUSES


def rolling_attempts_in_last_24h(outreach_attempts, now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now = now.astimezone(timezone.utc)
    cutoff = now - timedelta(hours=24)
    count = 0
    for item in outreach_attempts or []:
        if not consumes_live_quota(item):
            continue
        attempted_at = _parse_timestamp(item.get("attempted_at"))
        if attempted_at and cutoff <= attempted_at <= now:
            count += 1
    return count
