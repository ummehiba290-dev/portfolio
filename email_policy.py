from __future__ import annotations
import os, time, uuid, re
from datetime import datetime, timezone, timedelta
from email.utils import parseaddr
from crypto_guard import CryptoGuard
from scraper import is_valid_email_and_mx
BUSINESS_ADDRESS = '71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom'
DISCLOSURE = 'This is an advertisement from Ummehiba Enterprises.'
STOP = 'Reply STOP to opt out.'
CANONICAL_PORTFOLIO_URL = 'https://ummehiba-agency-hq.vercel.app/'
STRICT_EMAIL_RE = re.compile(r"(?=.{1,254}$)(?=.{1,64}@)[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:[.][A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?[.])+[A-Za-z]{2,63}$")
LIVE_QUOTA_STATUSES = {"SENT", "DELIVERED", "ATTEMPTING", "PENDING_SMTP"}
EXCLUDED_QUOTA_STATUSES = {
    "SIMULATED", "MOCK", "MOCK_SENT", "REJECTED", "INVALID",
    "DNS_FAILED", "POLICY_BLOCKED", "CANCELLED",
}


def _consumes_live_quota(item):
    """Fail conservatively: only explicitly excluded statuses release quota."""
    if not isinstance(item, dict):
        return False
    status = str(item.get("status") or "").strip().upper()
    return status not in EXCLUDED_QUOTA_STATUSES
class EmailPolicyError(RuntimeError): pass
def canonical_footer():
    return 'Ummehiba Enterprises\n' + BUSINESS_ADDRESS + '\n' + DISCLOSURE + '\n' + STOP
def _state():
    if not os.path.exists('agency_memory.enc'): raise EmailPolicyError('Encrypted CRM file missing; suppression cannot be verified')
    try: return CryptoGuard().load_crm_state()
    except Exception as exc: raise EmailPolicyError('Encrypted CRM unavailable; email blocked') from exc
def _save(state):
    try: CryptoGuard().save_crm_state(state)
    except Exception as exc: raise EmailPolicyError('CRM reservation could not be saved; email blocked') from exc
def authorize_and_reserve(recipient):
    address = parseaddr(str(recipient or ''))[1].strip().lower()
    if not address or address != str(recipient or '').strip() or address.count('@') != 1: raise EmailPolicyError('Invalid recipient')
    if not is_valid_email_and_mx(address, check_dns=True): raise EmailPolicyError('Recipient domain has no valid DNS MX route')
    state = _state()
    suppressed = {str(x).strip().lower() for x in state.get('suppression_list', [])}
    for lead in state.get('leads', []):
        if isinstance(lead, dict) and str(lead.get('status', '')).upper() in {'OPTED_OUT','SUPPRESSED','DO_NOT_CONTACT','BOUNCED','BOUNCED_SUPPRESSED','INVALID_LEAD'}:
            value = str(lead.get('email', '')).strip().lower()
            if value: suppressed.add(value)
    if address in suppressed: raise EmailPolicyError('Recipient is on central CRM suppression list')
    # Fail closed for historical hard-bounce records even if suppression_list is stale.
    if any(isinstance(item, dict) and str(item.get('email', '')).strip().lower() == address
           and str(item.get('status', '')).upper() in {'BOUNCED', 'INVALID_LEAD'}
           for item in state.get('outreach_attempts', [])):
        raise EmailPolicyError('Recipient is on central CRM suppression list after bounce/invalid lead')
    attempts = state.setdefault('outreach_attempts', [])
    now = datetime.now(timezone.utc); cutoff = now - timedelta(hours=24); recent = []
    for item in attempts:
        if not _consumes_live_quota(item): continue
        try:
            stamp = datetime.fromisoformat(str(item.get('attempted_at','')).replace('Z','+00:00'))
            if stamp.tzinfo is None: stamp = stamp.replace(tzinfo=timezone.utc)
            if cutoff <= stamp.astimezone(timezone.utc) <= now: recent.append(item)
        except (TypeError, ValueError): continue
    if len(recent) >= 24: raise EmailPolicyError('Rolling 24-hour email cap reached')
    run_id = os.getenv('GITHUB_RUN_ID','local')
    same = [x for x in recent if str(x.get('workflow_run_id','local')) == run_id]
    if len(same) >= 2: raise EmailPolicyError('Maximum two outbound first contacts per workflow run reached')
    if same:
        latest = max(datetime.fromisoformat(str(x['attempted_at']).replace('Z','+00:00')) for x in same)
        delay = 120 - (now-latest).total_seconds()
        if delay > 0: time.sleep(delay)
    token = str(uuid.uuid4())
    attempts.append({'attempt_id':token,'email':address,'status':'ATTEMPTING','attempted_at':datetime.now(timezone.utc).isoformat(),'workflow_run_id':run_id,'source':'inbound_proposal'})
    state['outreach_attempts'] = attempts; _save(state)
    return token
def finish_reservation(token, status, message_id=''):
    state = _state()
    for item in reversed(state.setdefault('outreach_attempts', [])):
        if isinstance(item, dict) and item.get('attempt_id') == token:
            item['status'] = status
            if message_id: item['message_id'] = message_id
            if status == 'SENT': item['sent_at'] = datetime.now(timezone.utc).isoformat()
            break
    _save(state)


def summarize_attempt_quota(attempts, max_per_run: int = 2, run_id: str = 'local', now=None) -> dict:
    """Explain the shared rolling quota without weakening any send-safety limits."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now = now.astimezone(timezone.utc)
    cutoff = now - timedelta(hours=24)
    recent = []
    for item in attempts or []:
        if not _consumes_live_quota(item):
            continue
        try:
            stamp = datetime.fromisoformat(str(item.get('attempted_at', '')).replace('Z', '+00:00'))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            stamp = stamp.astimezone(timezone.utc)
            if cutoff <= stamp <= now:
                recent.append(item)
        except (TypeError, ValueError):
            continue
    status_counts = {}
    excluded_counts = {}
    for item in attempts or []:
        if not isinstance(item, dict):
            continue
        try:
            stamp = datetime.fromisoformat(str(item.get('attempted_at', '')).replace('Z', '+00:00'))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            stamp = stamp.astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        if not (cutoff <= stamp <= now):
            continue
        status = str(item.get('status') or 'LEGACY_UNKNOWN').strip().upper()
        target = status_counts if _consumes_live_quota(item) else excluded_counts
        target[status] = target.get(status, 0) + 1
    same_run = sum(
        1 for item in recent
        if str(item.get('workflow_run_id', 'local')) == str(run_id)
    )
    per_run_limit = max(0, min(2, int(max_per_run)))
    rolling_remaining = max(0, 24 - len(recent))
    run_remaining = max(0, per_run_limit - same_run)
    return {
        'attempts_last_24h': len(recent),
        'attempt_status_counts': status_counts,
        'excluded_attempt_status_counts': excluded_counts,
        'excluded_attempts_last_24h': sum(excluded_counts.values()),
        'same_run_attempts': same_run,
        'rolling_limit': 24,
        'rolling_remaining': rolling_remaining,
        'per_run_limit': per_run_limit,
        'per_run_remaining': run_remaining,
        'available_slots': min(rolling_remaining, run_remaining),
    }


def attempt_quota_snapshot(max_per_run: int = 2) -> dict:
    """Return a status-aware quota snapshot from the encrypted CRM ledger."""
    state = _state()
    return summarize_attempt_quota(
        state.get('outreach_attempts', []),
        max_per_run=max_per_run,
        run_id=os.getenv('GITHUB_RUN_ID', 'local'),
    )


def available_run_slots(max_per_run: int = 2) -> int:
    """Fail closed; reserve no more than the remaining shared per-run quota."""
    return attempt_quota_snapshot(max_per_run=max_per_run)['available_slots']
