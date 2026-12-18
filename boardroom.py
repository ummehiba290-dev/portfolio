import os
import json
import urllib.request
import urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional, Dict, Any

PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"


def _mask_client_email(value: str) -> str:
    email = str(value or "").strip()
    if "@" not in email:
        return "Not available"
    local, domain = email.rsplit("@", 1)
    return (local[:1] or "*") + "***@" + domain[:180]


def notify_boss_payment_intent(client_email: str, amount: str = "Not specified by client",
                               package: str = "To be confirmed", message: str = "",
                               webhook_url: Optional[str] = None, deal_status: str = "",
                               invoice_url: str = "", payment_txid: str = "",
                               txid_confirmed: bool = False) -> bool:
    """Fire @everyone only after a PAYMENT_PENDING invoice or confirmed EVM PAID transition."""
    import re
    status = str(deal_status or "").strip().upper()
    invoice = str(invoice_url or "").strip()
    txid = str(payment_txid or "").strip()
    invoice_gate = status == "PAYMENT_PENDING" and invoice.startswith(("https://", "http://"))
    manual_pending_gate = status == "PAYMENT_PENDING" and not invoice and bool(str(message or "").strip())
    txid_gate = (
        status == "PAID"
        and txid_confirmed is True
        and bool(re.fullmatch(r"0x[a-fA-F0-9]{64}", txid))
    )
    if not (invoice_gate or manual_pending_gate or txid_gate):
        print("[BOARDROOM] Boss red alert suppressed: payment status/evidence is not verified.")
        return False
    url = webhook_url or os.getenv("DISCORD_WEBHOOK_URL") or os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("BOSS_DISCORD")
    if not url:
        print("[BOARDROOM ERROR] Discord webhook missing; alert not delivered.")
        return False
    proof = invoice if invoice_gate else ("Manual invoice approval pending; no invoice issued." if manual_pending_gate else txid)
    payload = {
        "content": "@everyone 🔥 BOSS PAYMENT ALERT! 🔥",
        "allowed_mentions": {"parse": ["everyone"]},
        "embeds": [{
            "title": "🔥 PAYMENT PENDING — MANUAL APPROVAL REQUIRED" if manual_pending_gate else "🔥 VERIFIED PAYMENT LIFECYCLE TRANSITION",
            "color": 15158332,
            "fields": [
                {"name": "Client Contact", "value": _mask_client_email(client_email), "inline": True},
                {"name": "Deal Status", "value": status, "inline": True},
                {"name": "Proposed Scope", "value": str(package)[:250], "inline": True},
                {"name": "Amount", "value": str(amount)[:100], "inline": True},
                {"name": "Verified Payment Evidence", "value": proof[:500], "inline": False},
                {"name": "Required Human Action", "value": "Verify the invoice or confirmed on-chain payment and reconcile the CRM.", "inline": False}
            ],
            "footer": {"text": "UMMEHIBA • GLOBAL AGENCY ENGINE"}
        }]
    }
    return _post_discord(url, payload, "BOSS PAYMENT ALERT")

def notify_boss_payment_pending(client_name: str, amount: str, project_tier: str,
                                client_email: str = "", message: str = "",
                                webhook_url: Optional[str] = None) -> bool:
    """Alert the Boss about payment intent without issuing or requiring an invoice."""
    url = webhook_url or os.getenv("DISCORD_WEBHOOK_URL") or os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("BOSS_DISCORD")
    if not url:
        print("[BOARDROOM ERROR] Payment-intent webhook missing; alert not delivered.")
        return False
    payload = {
        "content": f"@everyone 🔥 BOSS PAYMENT ALERT! 🔥 {str(client_name)[:100]} — {str(amount)[:60]} — {str(project_tier)[:120]}. Awaiting manual invoice approval.",
        "allowed_mentions": {"parse": ["everyone"]},
        "embeds": [{
            "title": "Payment intent requires manual approval",
            "fields": [
                {"name": "Client", "value": str(client_name)[:120], "inline": True},
                {"name": "Contact", "value": _mask_client_email(client_email), "inline": True},
                {"name": "Deal Amount", "value": str(amount)[:100], "inline": True},
                {"name": "Project Tier", "value": str(project_tier)[:200], "inline": True},
                {"name": "Client Message", "value": str(message)[:700] or "Payment intent detected", "inline": False},
                {"name": "Required Action", "value": "Boss must approve the final scope and invoice. No invoice or payment link was sent.", "inline": False}
            ]
        }]
    }
    return _post_discord(url, payload, "BOSS PAYMENT INTENT")


def notify_opt_out(domain: str, webhook_url: Optional[str] = None) -> bool:
    """Log a suppression event without mentioning or pinging everyone."""
    url = webhook_url or os.getenv("DISCORD_WEBHOOK_URL") or os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("BOSS_DISCORD")
    if not url:
        print("[BOARDROOM ERROR] Opt-out webhook missing; event retained in workflow logs.")
        return False
    payload = {
        "content": f"🚫 Opt-out: {str(domain or 'unknown-domain')[:180]} suppressed.",
        "allowed_mentions": {"parse": []},
    }
    return _post_discord(url, payload, "OPT-OUT SUPPRESSION")


def notify_boss_discount_request(client_name: str, amount: str, project_tier: str,
                                 discounted_amount: str, client_email: str = "",
                                 webhook_url: Optional[str] = None) -> bool:
    """Request explicit human approval for an immediate-payment discount; no @everyone ping."""
    url = webhook_url or os.getenv("DISCORD_WEBHOOK_URL") or os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("BOSS_DISCORD")
    if not url:
        print("[BOARDROOM ERROR] Discount approval webhook missing; request retained in workflow logs.")
        return False
    payload = {
        "content": "💬 Discount approval requested: " + str(client_name)[:100] + " — list " + chr(36) + str(amount)[:40] + " — requested " + chr(36) + str(discounted_amount)[:40] + " — " + str(project_tier)[:120] + ". Immediate-payment condition stated; Boss approval required.",
        "allowed_mentions": {"parse": []},
    }
    return _post_discord(url, payload, "DISCOUNT APPROVAL REQUEST")


def notify_engine_self_healed(step_name: str, error_type: str, remaining: int = 0, total: int = 0, webhook_url: Optional[str] = None) -> bool:
    """Notify the operator that a bounded fault was isolated; never pings everyone."""
    url = webhook_url or os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("BOSS_DISCORD") or os.getenv("BOSS_DISCORD_WEBHOOK") or os.getenv("DISCORD_WEBHOOK_URL")
    if not url:
        print("[SELF-HEALED ERROR] Discord webhook missing; event retained in workflow logs.")
        return False
    payload = {
        "content": f"⚠️ {str(step_name)[:60]} encountered {str(error_type)[:80]}. Isolated and skipped. Run continuing normally. {max(0, int(remaining))}/{max(0, int(total))} leads still queued.",
        "allowed_mentions": {"parse": []},
    }
    return _post_discord(url, payload, "ENGINE SELF-HEALED")


def send_cycle_telemetry(metrics: Dict[str, Any], cycle_details: Optional[Dict[str, Any]] = None,
                         webhook_url: Optional[str] = None) -> bool:
    """Send a factual per-run report. Counts are taken from CRM send records."""
    url = webhook_url or os.getenv("DISCORD_WEBHOOK_URL") or os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DEAL_LOCK_WEBHOOK")
    if not url:
        print("[BOARDROOM ERROR] Discord webhook missing; cycle report not delivered.")
        return False

    details = cycle_details or {}
    try:
        local_now = datetime.now(ZoneInfo("Asia/Karachi"))
    except Exception:
        local_now = datetime.now().astimezone()
    date_label = local_now.strftime("%Y-%m-%d %H:%M PKT")
    status = str(metrics.get("agency_status", "UNKNOWN"))
    run_number = os.getenv("GITHUB_RUN_NUMBER", "manual")
    sent = details.get("recent_outreach", [])
    if sent:
        lines = [
            f"• {str(item.get('business_name') or item.get('domain') or 'Business')[:70]} → {str(item.get('email') or '')[:100]} | Message-ID: {str(item.get('message_id') or 'not recorded')[:180]}"
            for item in sent[:8]
        ]
        outreach_text = "\n".join(lines)
    else:
        outreach_text = "• Is run mein koi verified live first-contact email send nahi hui."

    total_mails = int(metrics.get("total_mails_sent", 0) or 0)
    run_cold = int(metrics.get("cold_emails_sent_this_cycle", 0) or 0)
    run_replies = int(metrics.get("reply_emails_sent_this_cycle", 0) or 0)
    leads_found = max(0, int(metrics.get("leads_discovered_this_cycle", 0) or 0))
    emails_dispatched = max(0, int(metrics.get("emails_sent_this_cycle", run_cold + run_replies) or 0))
    qualified_replies = max(0, int(metrics.get("qualified_replies_this_cycle", 0) or 0))
    inbound_processed = max(0, int(os.getenv("INBOUND_INQUIRIES_PROCESSED", "0") or 0))
    used = int(details.get("attempts_last_24h", 0) or 0)
    limit = max(1, min(24, int(details.get("daily_attempt_limit", 24) or 24)))
    remaining = max(0, limit - used)
    discovered = max(0, int(metrics.get("discovered_count", leads_found) or 0))
    mx_valid = max(0, int(metrics.get("mx_valid_count", details.get("mx_valid_count", 0)) or 0))
    message_ids = [str(item.get("message_id") or "").strip() for item in sent if item.get("message_id")]
    msg_ids = ", ".join(message_ids[:8]) if message_ids else "none"
    summary_content = (
        f"📊 Cycle Report — Discovered: {discovered} | MX Valid: {mx_valid} "
        f"| Emails Sent: {emails_dispatched} (Message-IDs: {msg_ids}) "
        f"| Quota Remaining: {remaining}/{limit}"
    )
    cycle_limit = int(details.get("first_contact_cycle_limit", 1) or 0)
    platform_items = details.get("platform_opportunities", []) or []
    platform_lines = [
        f"• [{str(item.get('platform', 'Platform'))}] {str(item.get('title', 'Public opportunity'))[:90]}\n  {str(item.get('budget', '') or item.get('job_type', ''))[:50]} | {str(item.get('posted_at', ''))[:40]}\n  {str(item.get('url', ''))[:220]}"
        for item in platform_items[:4]
    ]
    platform_text = "\n".join(platform_lines) if platform_lines else "• No new public platform opportunities found this run."
    supervisor_text = str(details.get("supervisor_actions", "No automatic repairs required; pipeline checks completed."))[:1000]
    fields = [
        {"name": "🛠️ Supervisor / Auto-Healing", "value": supervisor_text, "inline": False},
        {"name": "📅 Date", "value": f"**{date_label}**", "inline": True},
        {"name": "⚙️ Run / Status", "value": f"#{run_number} • {status}", "inline": True},
        {"name": "📧 Email Agent (Closer)", "value": (
            f"• Total Mails Sent (verified CRM): **{total_mails}**\n"
            f"• Is Run Mein: **{run_cold + run_replies}** ({run_cold} fresh outreach + {run_replies} replies)\n"
            f"• Safety cap: **{cycle_limit} first-contact per run**, max **{limit} attempts per rolling 24 hours**\n"
            f"• 24h outreach quota: **{used}/{limit}** attempts; remaining **{remaining}**"
        ), "inline": False},
        {"name": "✉️ Recent Outreach Sent (actual successful sends)", "value": outreach_text[:1024], "inline": False},
        {"name": "🔎 Search Budget", "value": (
            f"• SerpApi account usage: **{int(metrics.get('serpapi_searches_this_month', 0) or 0)}/{int(metrics.get('serpapi_monthly_search_cap', 250) or 250)}**\n"
            f"• Engine safety budget: **{int(metrics.get('serpapi_app_search_cap', 240) or 240)}** searches/month"
        ), "inline": True},
        {"name": "🧭 Public Freelance Platforms (human review only)", "value": (
            f"• New public opportunity signals: **{int(metrics.get('platform_opportunities_discovered_this_cycle', 0) or 0)}**\n"
            f"• Total saved for review: **{int(metrics.get('platform_opportunities_total', 0) or 0)}**\n"
            f"{platform_text}"
        )[:1024], "inline": False},
        {"name": "🔍 Hunter Agent", "value": (
            f"• Unique business domains with a public contact email found and valid MX: **{int(details.get('hunted_total', 0) or 0)}** (mailbox existence is not confirmed)\n"
            f"• Newly found this run: **{int(metrics.get('leads_discovered_this_cycle', 0) or 0)}**\n"
            f"• Pending prospects preserved in encrypted CRM: **{int(details.get('pending_prospects_for_review', metrics.get('pending_prospects_for_review', 0)) or 0)}**\n"
            f"• Held for compliance review (not discarded): **{int(details.get('pending_compliance_review', metrics.get('pending_compliance_review', 0)) or 0)}**\n"
            f"• Remaining ready in queue after dispatch: **{int(details.get('ready_for_dispatch', metrics.get('ready_for_dispatch', 0)) or 0)}**\n"
            f"• Archived stale/non-target leads this run: **{int(details.get('archived_unqualified_this_cycle', metrics.get('archived_unqualified_this_cycle', 0)) or 0)}** (total **{int(details.get('archived_unqualified_total', metrics.get('archived_unqualified_total', 0)) or 0)}**)\n"
            "• MX validates the domain mail route, not mailbox existence\n"
            "• Client acquisition and inbound inquiries: official business email only"
        ), "inline": False},
        {"name": "🧠 Strategist", "value": (
            "• Global sector and market search rotates each run; only sourced businesses are counted\n"
            f"• Portfolio: {PORTFOLIO_URL}\n"
            "• No fabricated lead names, email addresses, audit findings or client claims"
        ), "inline": False},
        {"name": "📈 CRM & Deal Desk", "value": (
            f"• Inbound replies: **{int(metrics.get('inbound_replies_this_cycle', 0) or 0)}**\n"
            f"• Deals awaiting human payment review: **{int(metrics.get('payment_action_required', 0) or 0)}**\n"
            f"• Bounces: **{int(metrics.get('bounces_this_cycle', 0) or 0)}**\n"
            "• Invoice/payment requests remain human-approved"
        ), "inline": False}
    ]
    payload = {"content": summary_content, "embeds": [{
        "title": "UMME HIBA GLOBAL AGENCY ENGINE REPORT",
        "description": "Per-run operational report • verified CRM and execution data only",
        "color": 3447003 if status == "PRODUCTION" else 15844367,
        "fields": fields,
        "footer": {"text": "UMME HIBA • Global Agency Engine | Targets are not reported as completed work"}
    }]}
    return _post_discord(url, payload, "CYCLE REPORT")


def _post_discord(url: str, payload: Dict[str, Any], label: str) -> bool:
    """Try configured Discord webhooks in priority order without exposing URLs."""
    candidates = [
        url,
        os.getenv("DISCORD_BOSS_WEBHOOK", ""),
        os.getenv("DEAL_LOCK_WEBHOOK", ""),
        os.getenv("BOSS_DISCORD", ""),
        os.getenv("BOSS_DISCORD_WEBHOOK", ""),
        os.getenv("DISCORD_WEBHOOK_URL", ""),
    ]
    seen = set()
    ordered = []
    for candidate in candidates:
        candidate = str(candidate or "").strip()
        if candidate and candidate not in seen:
            seen.add(candidate)
            ordered.append(candidate)
    if not ordered:
        print(f"[{label} ERROR] No Discord webhook is configured.")
        return False

    last_status = None
    last_error = None
    for index, candidate in enumerate(ordered):
        try:
            req = urllib.request.Request(
                candidate, data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "UmmehibaAgency/2.0"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                delivered = response.status in (200, 204)
                print(f"[{label}] Discord HTTP {response.status}")
                if delivered:
                    return True
                last_status = response.status
        except urllib.error.HTTPError as exc:
            last_status = exc.code
            print(f"[{label}] Discord webhook rejected (HTTP {exc.code}); trying configured fallback if available.")
        except Exception as exc:
            last_error = type(exc).__name__
            print(f"[{label}] Discord delivery failed ({last_error}); trying configured fallback if available.")
    if last_status is not None:
        print(f"[{label} ERROR] All configured Discord webhooks failed; last HTTP status {last_status}.")
    else:
        print(f"[{label} ERROR] All configured Discord webhooks failed ({last_error or 'unknown error'}).")
    return False
