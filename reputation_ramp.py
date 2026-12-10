"""Conservative, evidence-based daily email caps for the agency sender.

The policy uses rolling 30-day SMTP outcomes already recorded in the encrypted CRM.
It never raises volume on the basis of calendar time alone. Gmail Postmaster/complaint
telemetry is not currently integrated, so this module deliberately caps automatic
ramp-up at a hard ceiling of 15 first-contact attempts per rolling 24 hours.
"""
from datetime import datetime, timezone, timedelta

BASE_DAILY_CAP = 6
MAX_AUTOMATIC_DAILY_CAP = 15
RAMP_TIERS = (
    (150, 15),
    (75, 15),
    (30, 10),
)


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


def evaluate_email_ramp(outreach_attempts, leads, now=None):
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

    sent = [item for item in recent if item.get("status") in {"SENT", "BOUNCED"}]
    bounced = sum(1 for item in sent if item.get("status") == "BOUNCED")
    opted_out = sum(1 for lead in (leads or []) if isinstance(lead, dict)
                    and lead.get("status") == "OPTED_OUT"
                    and (_parse_timestamp(lead.get("last_updated")) or cutoff) >= cutoff)
    sent_count = len(sent)
    bounce_rate = bounced / sent_count if sent_count else 0.0
    opt_out_rate = opted_out / sent_count if sent_count else 0.0

    cap = BASE_DAILY_CAP
    stage = "warmup_6"
    # Any evidence of poor deliverability freezes the sender at the base cap.
    quality_ok = bounce_rate <= 0.02 and opt_out_rate <= 0.01
    if quality_ok:
        for minimum_sent, tier_cap in RAMP_TIERS:
            if sent_count >= minimum_sent:
                cap = tier_cap
                stage = f"ramp_{tier_cap}"
                break

    return {
        "daily_cap": min(cap, MAX_AUTOMATIC_DAILY_CAP),
        "stage": stage,
        "sent_30d": sent_count,
        "bounced_30d": bounced,
        "opted_out_30d": opted_out,
        "bounce_rate": round(bounce_rate, 4),
        "opt_out_rate": round(opt_out_rate, 4),
        "quality_ok": quality_ok,
        "automatic_ceiling": MAX_AUTOMATIC_DAILY_CAP,
        "note": "50/day remains gated until authenticated complaint/reputation telemetry is integrated.",
    }


def rolling_attempts_in_last_24h(outreach_attempts, now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    cutoff = now.astimezone(timezone.utc) - timedelta(hours=24)
    count = 0
    for item in outreach_attempts or []:
        if not isinstance(item, dict):
            continue
        attempted_at = _parse_timestamp(item.get("attempted_at"))
        if attempted_at and cutoff <= attempted_at <= now.astimezone(timezone.utc):
            count += 1
    return count
