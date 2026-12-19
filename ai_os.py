import os
import re
import hashlib
import copy
import time
import json
import traceback
import urllib.request
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional

from crypto_guard import CryptoGuard
from scraper import discover_verified_leads, discover_osm_b2b_leads, enrich_lead_public_profile, extract_actual_domain, refresh_public_country_evidence, _is_excluded_directory_result, EXCLUDED_DIRECTORY_DOMAINS, is_valid_email_and_mx
from researcher import audit_website
from strategist import generate_pitch, generate_deal_closer_reply, scope_price_quote
from commander import EmailCommander
from boardroom import notify_boss_payment_pending, notify_boss_discount_request, notify_opt_out, send_cycle_telemetry, notify_engine_self_healed
from compliance import check_outreach_compliance
from email_policy import available_run_slots, summarize_attempt_quota, STRICT_EMAIL_RE
from platform_hunter import discover_platform_opportunities
from reputation_ramp import evaluate_email_ramp, rolling_attempts_in_last_24h, reconcile_ghost_bounces, record_probation_run
from pipeline_watchdog import discover_with_fallback, summarize_repairs, recover_until_compliant
from agent_recovery_controller import AgentRecoveryController, retry_transient, sanitize_pending_queue, alert_degraded_agents


class IntentResult(str):
    """String intent result with legacy comparison aliases for existing integrations."""
    def __new__(cls, value: str, confidence: float = 1.0, raw_data: Optional[dict] = None):
        obj = str.__new__(cls, value)
        obj.confidence = confidence
        obj.raw_data = raw_data or {}
        return obj

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, str):
            return False
        left = str(self).upper().strip().replace(" ", "_").replace("-", "_")
        right = str(other).upper().strip().replace(" ", "_").replace("-", "_")
        aliases = [
            {"PAYMENT_INTENT", "PAYMENT_QUERY", "PAYMENT_READY", "READY_TO_PAY", "INVOICE_REQUEST"},
            {"DEAL_ACCEPTANCE", "DEAL_ACCEPTED", "DEAL_WON"},
            {"OPT_OUT", "UNSUBSCRIBE", "STOP", "REMOVE", "DO_NOT_CONTACT"},
            {"GENERAL_INQUIRY", "INQUIRY", "INTERESTED", "QUESTION", "INFO_REQUEST", "PRICING_INQUIRY"},
            {"NOT_INTERESTED", "OBJECTION", "REJECT", "NO_THANKS", "DECLINED"},
        ]
        return left == right or any(left in group and right in group for group in aliases)

    def __ne__(self, other: Any) -> bool:
        return not self.__eq__(other)

    def __hash__(self) -> int:
        return hash(str(self).upper().strip().replace(" ", "_").replace("-", "_"))


def has_explicit_deal_acceptance(text: str, body: Optional[str] = None) -> bool:
    """True only when a prospect clearly agrees to proceed, not for invoice questions alone."""
    if body is not None:
        text = body
    if not isinstance(text, str) or not text.strip():
        return False
    lower = text.lower()
    if any(x in lower for x in ("what is included", "how much", "what's the price", "what is your pricing", "any discount", "can you do $", "could you reduce")):
        return False
    patterns = (
        r"\bwe accept (your |the )?(proposal|offer|quote|package)\b",
        r"\bwe agree to (the )?(proposal|scope|terms|quote)\b",
        r"\b(we|i) (want|would like) to move forward\b",
        r"\b(ready|happy) to (proceed|start|move forward|hire you)\b",
        r"\blet'?s (start|proceed|do it|move forward)\b",
        r"\bplease proceed\b",
        r"\bgo ahead with (the )?(project|proposal|package|scope)\b",
        r"\bconfirmed,? let's start\b",
        r"\b(ready|happy) to pay\b",
    )
    return any(re.search(pattern, lower) for pattern in patterns)


def classify_inbound_intent(reply_text: str, subject: Optional[str] = None, body: Optional[str] = None) -> IntentResult:
    if body is not None:
        reply_text = body
    elif subject is not None:
        reply_text = subject
    if not isinstance(reply_text, str) or not reply_text.strip():
        return IntentResult("GENERAL_INQUIRY")
    lower = reply_text.lower().strip()

    opt_out = (
        "unsubscribe", "opt out", "opt-out", "remove", "do not email", "don't email",
        "stop emailing", "stop contacting", "take me off", "do not contact", "don't contact",
        "do not follow up", "don't follow up", "no further emails", "not interested",
    )
    if re.search(r"\bstop\b", lower) or re.fullmatch(r"(?:please\s+)?(?:unsubscribe|remove)(?:\s+me)?[\s.!]*", lower):
        return IntentResult("OPT_OUT")
    if any(term in lower for term in opt_out):
        return IntentResult("OPT_OUT")

    objections = (
        "no thanks", "no thank you", "pass on this",
        "not looking", "not at this time", "not right now", "too expensive",
        "too costly", "outside our budget", "over our budget",
    )
    if any(term in lower for term in objections):
        return IntentResult("NOT_INTERESTED")

    payment_terms = (
        "send the invoice", "send invoice", "payment link", "payment details",
        "bank details", "wire", "where do we pay", "how do i pay", "how can we pay",
        "ready to pay", "pay the deposit", "payment method", "crypto", "usdt",
    )
    if has_explicit_deal_acceptance(reply_text) or any(term in lower for term in payment_terms):
        return IntentResult("PAYMENT_INTENT")

    proposal_terms = ("pricing and scope", "scope and pricing", "proposal", "formal quote", "project estimate")
    if any(term in lower for term in proposal_terms):
        return IntentResult("PROPOSAL_REQUEST")
    return IntentResult("GENERAL_INQUIRY")


def process_inbound_reply(lead: dict, reply_text: str) -> Dict[str, Any]:
    """Classify one reply and isolate all negotiation/notification failures per lead."""
    try:
        lead = lead if isinstance(lead, dict) else {}
        intent = classify_inbound_intent(reply_text)
        if intent == "OPT_OUT":
            return {"intent": intent, "new_status": "OPTED_OUT", "boss_alerted": False, "action": "SUPPRESS"}
        if intent == "PAYMENT_INTENT":
            quote = scope_price_quote(str(lead.get("project_brief") or reply_text), lead)
            amount = lead.get("quoted_amount") or lead.get("deal_amount") or quote.get("amount", 1250)
            tier = lead.get("project_tier") or quote.get("label", "Custom scope")
            lead["deal_amount"] = amount
            lead["quoted_amount"] = amount
            lead["project_tier"] = tier
            lead["deal_status"] = "PAYMENT_PENDING"
            notified = notify_boss_payment_pending(
                client_name=lead.get("business_name", "Client"),
                client_email=lead.get("email", "unknown"),
                amount=chr(36) + f"{int(amount):,} USD" if str(amount).replace(".", "", 1).isdigit() else str(amount),
                project_tier=tier,
                message=reply_text,
            )
            payment_reply = generate_deal_closer_reply(reply_text, lead, "PAYMENT_INTENT")
            return {
                "intent": intent, "deal_accepted": has_explicit_deal_acceptance(reply_text),
                "new_status": "DEAL_ACCEPTED_AWAITING_PAYMENT" if has_explicit_deal_acceptance(reply_text) else "PAYMENT_QUERY_REQUIRES_HUMAN", "deal_status": "PAYMENT_PENDING",
                "quoted_amount": amount, "project_tier": tier,
                "boss_alerted": False, "boss_notified": notified, "action": "BOSS_MANUAL_APPROVAL_NOTICE" if notified else "BOSS_NOTICE_DELIVERY_FAILED",
                "invoice_issued": False, "closer_reply": payment_reply,
            }
        if intent == "NOT_INTERESTED":
            return {"intent": intent, "new_status": "DECLINED", "boss_alerted": False, "action": "ARCHIVE"}
        closer_reply = generate_deal_closer_reply(reply_text, lead, str(intent))
        quote = closer_reply.get("quote", {}) if isinstance(closer_reply, dict) else {}
        if closer_reply.get("action") == "REQUEST_BOSS_DISCOUNT_APPROVAL":
            try:
                notify_boss_discount_request(
                    client_name=lead.get("business_name") or lead.get("domain") or "Unidentified client",
                    amount=str(quote.get("amount", lead.get("deal_amount", "TBC"))),
                    project_tier=str(quote.get("label", lead.get("project_tier", "Custom scope"))),
                    discounted_amount=str(int(max(1000, float(quote.get("amount", 1250)) * 0.90))),
                    client_email=lead.get("email", ""),
                )
            except Exception as exc:
                print(f"[DISCOUNT ALERT] Isolated ({type(exc).__name__}: {exc}); reply processing continues.")
        return {
            "intent": intent, "new_status": "REPLIED", "boss_alerted": False,
            "closer_reply": closer_reply, "action": closer_reply.get("action", "DRAFT_REPLY"),
            "quoted_amount": quote.get("amount"), "project_tier": quote.get("label"),
        }
    except Exception as exc:
        print(f"[INBOUND NEGOTIATION] Lead isolated ({type(exc).__name__}: {exc}); next reply will continue.")
        return {"intent": "GENERAL_INQUIRY", "new_status": "REPLIED", "boss_alerted": False,
                "action": "SAFE_FALLBACK", "closer_reply": {"reply_body": "Thank you. We will review the scope and send a written quotation for your approval."}}


def _apply_country_refresh_result(lead: dict, refreshed_country: dict) -> None:
    """Merge fresh public evidence without weaker hints erasing verification."""
    if not isinstance(lead, dict) or not isinstance(refreshed_country, dict):
        return
    for key in ("public_business_address", "public_business_phone", "public_business_address_source_url", "structured_country"):
        if refreshed_country.get(key):
            lead[key] = refreshed_country[key]
    if refreshed_country.get("country_verified") is True:
        lead.update({
            "country": refreshed_country.get("country", ""),
            "country_code": refreshed_country.get("country", ""),
            "country_name": refreshed_country.get("country_name", ""),
            "country_verified": True,
            "country_source": refreshed_country.get("country_source", ""),
            "country_evidence": refreshed_country.get("country_evidence", {}),
            "country_tld_hint": refreshed_country.get("country_tld_hint", lead.get("country_tld_hint", "")),
            "country_tld_hint_only": False,
        })
        lead.pop("market_country_hint", None)
        lead.pop("market_country_hint_source", None)
        lead.pop("country_inference_source", None)
        return
    if lead.get("country_verified") is True:
        return
    inferred_hint = str(lead.get("country_search_hint") or "").strip().upper() or str(refreshed_country.get("country_tld_hint") or lead.get("country_tld_hint") or "").strip().upper()
    if inferred_hint in {"US", "GB", "CA", "AU", "AE"}:
        lead["market_country_hint"] = inferred_hint
        lead["market_country_hint_source"] = "active_search_query" if lead.get("country_search_hint") else "ccTLD"
        lead["country_inference_source"] = lead["market_country_hint_source"]
        lead["country_tld_hint"] = str(refreshed_country.get("country_tld_hint") or lead.get("country_tld_hint") or "")
        lead["country_tld_hint_only"] = True


def _restore_verified_osm_geo_metadata(lead: dict) -> bool:
    """Restore a previously persisted, internally consistent OSM geo record.

    OSM verifies the mapped place and country metadata only; it does not prove
    legal registration, consent, corporate subscriber status, or marketing permission.
    """
    if not isinstance(lead, dict):
        return False
    meta = lead.get("osm_metadata") if isinstance(lead.get("osm_metadata"), dict) else {}
    domain = str(lead.get("domain", "")).strip().lower()
    meta_domain = str(meta.get("domain", "")).strip().lower()
    country = str(meta.get("country_code", "")).strip().upper()
    if not (
        lead.get("osm_metadata_verified") is True
        and meta.get("verified") is True
        and str(meta.get("provider", "")).casefold() in {"openstreetmap_nominatim", "osm_nominatim"}
        and domain and meta_domain == domain
        and str(meta.get("business_name", "")).strip()
        and str(meta.get("city", "")).strip()
        and country in {"US", "GB", "CA", "AU", "AE"}
    ):
        return False
    lead.update({
        "business_name": lead.get("business_name") or meta.get("business_name"),
        "website": lead.get("website") or meta.get("website"),
        "country": country,
        "country_code": country,
        "country_name": meta.get("country_name", ""),
        "city": lead.get("city") or meta.get("city", ""),
        "state": lead.get("state") or meta.get("state", ""),
        "postal_code": lead.get("postal_code") or meta.get("postal_code", ""),
        "postal_address": lead.get("postal_address") or meta.get("address", ""),
        "public_business_address": lead.get("public_business_address") or meta.get("address", ""),
        "phone": lead.get("phone") or meta.get("phone", ""),
        "public_business_phone": lead.get("public_business_phone") or meta.get("phone", ""),
        "category": lead.get("category") or meta.get("category", "commercial_business"),
        "source": "osm_nominatim_verified",
        "country_verified": True,
        "country_source": "openstreetmap_nominatim_search_api_public_business_address",
        "country_evidence": {
            **(lead.get("country_evidence") if isinstance(lead.get("country_evidence"), dict) else {}),
            "verified": True,
            "country_code": country,
            "source": "openstreetmap_nominatim_search_api_public_business_address",
            "osm_id": meta.get("osm_id", ""),
            "osm_type": meta.get("osm_type", ""),
        },
    })
    return True


def _country_gate_reason(lead: dict, verified_country: str) -> str:
    if lead.get("country_verified") is not True:
        return "business country remains unverified after public address/phone and Nominatim checks"
    if verified_country not in {"US", "GB", "CA", "AU", "AE"}:
        return "verified recipient country is outside the approved Hunter markets (US/GB/CA/AU/AE)"
    return ""

def record_country_verification_attempt(lead: dict, outcome: str, checked_at: Optional[str] = None) -> bool:
    """Count only completed negative checks; transient failures never consume the two-attempt TTL."""
    if not isinstance(lead, dict) or outcome not in {"definitive_failure", "no_public_address"}:
        if isinstance(lead, dict) and outcome == "transient_error":
            lead["country_verification_last_outcome"] = "transient_error"
            lead["country_verification_last_transient_at"] = checked_at or datetime.now(timezone.utc).isoformat()
        return False
    checked_at = checked_at or datetime.now(timezone.utc).isoformat()
    attempts = max(0, int(lead.get("country_verification_attempts", 0) or 0)) + 1
    lead["country_verification_attempts"] = attempts
    lead["country_verification_last_attempt_at"] = checked_at
    lead["country_verification_last_outcome"] = outcome
    return attempts >= 2


def _is_country_verification_failure(reason: str) -> bool:
    text = str(reason or "").casefold()
    return "country lacks verified" in text or "country could not be verified" in text


def queue_has_eligible_compliant_candidate(
    prospect_pool: list,
    existing_emails: Optional[set] = None,
    existing_domains: Optional[set] = None,
    attempted_emails: Optional[set] = None,
    attempted_domains: Optional[set] = None,
    suppressed: Optional[set] = None,
) -> bool:
    """Check only uncontacted, unsuppressed queue items that pass compliance."""
    blocked_emails = {
        str(value).strip().lower()
        for group in (existing_emails, attempted_emails, suppressed)
        for value in (group or set())
    }
    blocked_domains = {
        str(value).strip().lower()
        for group in (existing_domains, attempted_domains)
        for value in (group or set())
    }
    for lead in prospect_pool or []:
        if not isinstance(lead, dict) or str(lead.get("status", "")).upper() == "ARCHIVED_UNQUALIFIED":
            continue
        email_addr = str(lead.get("email", "")).strip().lower()
        domain = str(lead.get("domain", "")).strip().lower()
        if not email_addr or not domain or email_addr in blocked_emails or domain in blocked_domains:
            continue
        if check_outreach_compliance(lead)[0]:
            return True
    return False


def process_inbound_replies(commander: EmailCommander, crm_data: dict) -> Dict[str, Any]:
    raw_replies = commander.fetch_inbound_replies()
    processed_ids = set(crm_data.setdefault("processed_reply_ids", []))
    leads_by_email = {lead.get("email", "").lower(): lead for lead in crm_data.get("leads", [])}
    processed_count = 0
    qualified_replies = 0
    duplicate_count = 0
    auto_replies_sent = 0
    bounce_count = 0
    for item in raw_replies:
        stable_id = item.get("uid") or hashlib.sha256(
            (item.get("from", "") + item.get("subject", "") + item.get("body", "")).encode()
        ).hexdigest()
        if stable_id in processed_ids:
            duplicate_count += 1
            continue

        if item.get("is_bounce"):
            recipient = str(item.get("bounced_recipient", "")).strip().lower()
            original_message_id = str(item.get("original_message_id", "")).strip()
            now = datetime.now(timezone.utc)
            matching_attempt = None
            if original_message_id and recipient and "@" in recipient and not any(ch in recipient for ch in "\r\n <>"):
                for attempt in crm_data.get("outreach_attempts", []):
                    if not isinstance(attempt, dict):
                        continue
                    if str(attempt.get("email", "")).strip().lower() != recipient:
                        continue
                    if str(attempt.get("message_id", "")).strip() != original_message_id:
                        continue
                    if str(attempt.get("status", "")).upper() != "SENT":
                        continue
                    try:
                        sent_at = datetime.fromisoformat(str(attempt.get("sent_at", "")).replace("Z", "+00:00"))
                        if sent_at.tzinfo is None:
                            sent_at = sent_at.replace(tzinfo=timezone.utc)
                    except (TypeError, ValueError):
                        continue
                    if now - sent_at > timedelta(hours=24) or sent_at > now + timedelta(minutes=5):
                        continue
                    received_raw = str(item.get("received_at", "")).strip()
                    if received_raw:
                        try:
                            received_at = datetime.fromisoformat(received_raw.replace("Z", "+00:00"))
                            if received_at.tzinfo is None:
                                received_at = received_at.replace(tzinfo=timezone.utc)
                        except ValueError:
                            continue
                        if received_at < sent_at - timedelta(minutes=5) or received_at - sent_at > timedelta(hours=24):
                            continue
                    matching_attempt = attempt
                    break
            # Ignore legacy daemons and unrelated DSNs: a bounce must correlate
            # to this sender's own campaign Message-ID and a SENT attempt <24h old.
            if matching_attempt:
                suppression = crm_data.setdefault("suppression_list", [])
                if recipient not in {str(value).lower() for value in suppression}:
                    suppression.append(recipient)
                bounced_domain = recipient.rsplit("@", 1)[1].lower()
                suppressed_domains = crm_data.setdefault("suppressed_domains", [])
                if bounced_domain not in {str(value).lower() for value in suppressed_domains}:
                    suppressed_domains.append(bounced_domain)
                for candidate in crm_data.get("leads", []):
                    if not isinstance(candidate, dict):
                        continue
                    candidate_domain = str(candidate.get("domain", "")).lower().removeprefix("www.")
                    candidate_email_domain = str(candidate.get("email", "")).lower().rsplit("@", 1)[-1]
                    if candidate_domain == bounced_domain or candidate_email_domain == bounced_domain:
                        candidate["status"] = "BOUNCED"
                        candidate["is_eligible"] = False
                        candidate["outreach_ready"] = False
                        candidate["last_updated"] = now.isoformat()
                matching_attempt["status"] = "BOUNCED"
                matching_attempt["bounced_at"] = now.isoformat()
                matching_attempt["bounce_original_message_id"] = original_message_id
                matching_attempt["bounce_received_at"] = received_at.isoformat() if received_raw else now.isoformat()
                bounce_count += 1
            else:
                print("[BOUNCE IGNORED] DSN did not match a recent sent campaign Message-ID.")
            processed_ids.add(stable_id)
            continue

        sender = item.get("from", "").lower().strip()
        lead = leads_by_email.get(sender)
        if not lead:
            continue
        body = item.get("body", "")
        subject = item.get("subject", "")
        # Some mail clients send a one-word opt-out in the subject with an empty body.
        intent_text = "\n".join(part for part in (subject, body) if isinstance(part, str) and part.strip())
        try:
            result = process_inbound_reply(lead, intent_text)
            lead["status"] = result["new_status"]
            if result.get("deal_status"):
                lead["deal_status"] = result["deal_status"]
            if result.get("quoted_amount") is not None:
                lead["quoted_amount"] = result["quoted_amount"]
                lead["deal_amount"] = result["quoted_amount"]
            if result.get("project_tier"):
                lead["project_tier"] = result["project_tier"]
            if result["new_status"] == "OPTED_OUT":
                suppressed = crm_data.setdefault("suppression_list", [])
                opted_out_email = lead.get("email", "").strip().lower()
                if opted_out_email and opted_out_email not in {str(x).lower() for x in suppressed}:
                    suppressed.append(opted_out_email)
                lead["is_eligible"] = False
                lead["outreach_ready"] = False
                lead["follow_up_status"] = "CANCELLED"
                lead["next_follow_up_at"] = None
                lead["follow_up_cancelled_at"] = datetime.now(timezone.utc).isoformat()
                for queue_key in ("scheduled_followups", "followups", "follow_up_queue"):
                    queue = crm_data.get(queue_key, [])
                    if isinstance(queue, list):
                        for followup in queue:
                            if isinstance(followup, dict) and str(followup.get("email", "")).strip().lower() == opted_out_email:
                                followup["status"] = "CANCELLED"
                                followup["cancelled_at"] = lead["follow_up_cancelled_at"]
                try:
                    notify_opt_out(str(lead.get("domain") or sender.rsplit("@", 1)[-1]))
                except Exception as exc:
                    print(f"[OPT-OUT ALERT] Isolated ({type(exc).__name__}: {exc}); suppression retained.")
            lead["last_reply"] = body[:500]
            lead["last_updated"] = datetime.now(timezone.utc).isoformat()
            lead["last_intent"] = str(result["intent"])
            processed_ids.add(stable_id)
            processed_count += 1
            if result["new_status"] == "REPLIED":
                qualified_replies += 1
            if result.get("closer_reply") and (result["new_status"] == "REPLIED" or result.get("deal_status") == "PAYMENT_PENDING"):
                reply_body = result["closer_reply"].get("reply_body", "")
                subject = item.get("subject", "").strip()
                if reply_body and commander.send_email(sender, subject if subject.lower().startswith("re:") else "Re: " + subject, reply_body):
                    auto_replies_sent += 1
        except Exception as exc:
            print(f"[INBOUND REPLY] Per-lead processing isolated ({type(exc).__name__}: {exc}); continuing.")
            processed_ids.add(stable_id)
    crm_data["processed_reply_ids"] = list(processed_ids)[-5000:]
    return {"replies_processed": processed_count, "qualified_replies": qualified_replies, "duplicates_skipped": duplicate_count, "auto_replies_sent": auto_replies_sent, "bounces_processed": bounce_count}


def merge_discovered_prospects(
    prospect_pool: list,
    discovered: list,
    existing_emails: Optional[set] = None,
    existing_domains: Optional[set] = None,
    suppressed: Optional[set] = None,
) -> list:
    """Merge fresh discoveries into a persistent queue without duplicating or re-adding contacted leads."""
    existing_emails = {str(value).strip().lower() for value in (existing_emails or set())}
    existing_domains = {str(value).strip().lower() for value in (existing_domains or set())}
    suppressed = {str(value).strip().lower() for value in (suppressed or set())}
    pool = [item for item in (prospect_pool or []) if isinstance(item, dict)]
    known = {
        (str(item.get("email", "")).strip().lower(), str(item.get("domain", "")).strip().lower())
        for item in pool
    }
    for item in discovered or []:
        if not isinstance(item, dict):
            continue
        email_addr = str(item.get("email", "")).strip().lower()
        domain = str(item.get("domain", "")).strip().lower()
        key = (email_addr, domain)
        if (
            email_addr and domain and key not in known
            and email_addr not in existing_emails
            and email_addr not in suppressed
            and domain not in existing_domains
            and item.get("email_mx_verified") is not False
        ):
            technically_qualified = (
                item.get("email_mx_verified") is True
                and item.get("public_email_evidence") is True
            )
            item.setdefault("status", "QUALIFIED" if technically_qualified else "PENDING")
            item["qualification_status"] = "QUALIFIED" if technically_qualified else "PENDING_EVIDENCE"
            item.setdefault("crm_queued_at", datetime.now(timezone.utc).isoformat())
            item.setdefault("is_eligible", False)
            item.setdefault("outreach_ready", False)
            pool.append(item)
            known.add(key)
    return pool


def restore_cycle_archived_prospects(
    crm_state: dict,
    prospect_pool: list,
    existing_emails: Optional[set] = None,
    existing_domains: Optional[set] = None,
    suppressed: Optional[set] = None,
) -> tuple:
    """Restore only leads auto-archived because a prior cycle ended; re-run all gates."""
    existing_emails = {str(x).strip().lower() for x in (existing_emails or set())}
    existing_domains = {str(x).strip().lower() for x in (existing_domains or set())}
    suppressed = {str(x).strip().lower() for x in (suppressed or set())}
    pool = [x for x in (prospect_pool or []) if isinstance(x, dict)]
    known = {
        (str(x.get("email", "")).strip().lower(), str(x.get("domain", "")).strip().lower())
        for x in pool
    }
    restored = 0
    for archived in crm_state.get("archived_unqualified", []):
        if not isinstance(archived, dict) or archived.get("run_cycle_archived") is not True or archived.get("rediscovery_allowed") is not True:
            continue
        email_addr = str(archived.get("email", "")).strip().lower()
        domain = str(archived.get("domain", "")).strip().lower()
        key = (email_addr, domain)
        if (not email_addr or not domain or key in known or email_addr in existing_emails
                or email_addr in suppressed or domain in existing_domains):
            continue
        lead = copy.deepcopy(archived)
        for field in ("archived_at", "archive_reason", "run_cycle_archived"):
            lead.pop(field, None)
        lead["status"] = "PENDING_COUNTRY_VERIFICATION" if lead.get("country_verified") is not True else "PENDING_COMPLIANCE_REVIEW"
        lead["qualification_status"] = "QUALIFIED" if lead.get("email_mx_verified") is True and lead.get("public_email_evidence") is True else "PENDING_EVIDENCE"
        lead["is_eligible"] = False
        lead["outreach_ready"] = False
        lead["dispatch_status"] = "NOT_DISPATCHABLE"
        lead["rediscovery_allowed"] = True
        pool.append(lead)
        known.add(key)
        restored += 1
    return pool, restored


def archive_forward_only_stale_prospects(
    prospect_pool: list,
    crm_state: dict,
    checked_at: Optional[str] = None,
) -> tuple:
    """One-time archive of the pre-existing held queue; never re-enrich these records."""
    if crm_state.get("forward_only_stale_archive_completed") is True:
        return list(prospect_pool or []), 0
    checked_at = checked_at or datetime.now(timezone.utc).isoformat()
    archive = crm_state.setdefault("archived_stale", [])
    archived_keys = {
        (str(item.get("email", "")).strip().lower(), str(item.get("domain", "")).strip().lower())
        for item in archive if isinstance(item, dict)
    }
    kept = []
    archived_count = 0
    for lead in prospect_pool or []:
        if not isinstance(lead, dict):
            continue
        status = str(lead.get("status", "")).upper()
        held = (
            status in {"HELD", "PENDING_COMPLIANCE_REVIEW", "PENDING_COUNTRY_VERIFICATION",
                       "PENDING_EVIDENCE", "PENDING_AUDIT_RETRY", "PENDING_AUDIT"}
            or lead.get("is_eligible") is False
            or lead.get("outreach_ready") is False
            or lead.get("dispatch_status") in {"HELD", "PENDING_COMPLIANCE_REVIEW", "NOT_DISPATCHABLE"}
        )
        if not held:
            kept.append(lead)
            continue
        lead.update({
            "status": "ARCHIVED_STALE",
            "qualification_status": "ARCHIVED_STALE",
            "archived_at": checked_at,
            "archive_reason": "Forward-only reset: pre-existing held prospect archived; no further enrichment or rediscovery",
            "is_eligible": False,
            "outreach_ready": False,
            "dispatch_status": "NOT_DISPATCHABLE",
            "rediscovery_allowed": False,
            "forward_only_stale": True,
        })
        key = (str(lead.get("email", "")).strip().lower(), str(lead.get("domain", "")).strip().lower())
        if key not in archived_keys:
            archive.append(lead)
            archived_keys.add(key)
        archived_count += 1
    crm_state["archived_stale"] = archive
    crm_state["forward_only_stale_archive_completed"] = True
    return kept, archived_count


def emergency_discover_compliant_leads(discover_fn, passes_compliance_fn, events=None) -> list:
    """Run all 50 DDG queries across all five approved markets before returning qualified leads."""
    queries = [
        # United States
        "dental clinic New York NY contact email",
        "law firm Chicago IL about us phone address",
        "medical clinic Austin TX contact email",
        "HVAC contractor Phoenix AZ about us phone address",
        "roofing company Seattle WA contact email",
        "accounting firm Boston MA about us phone address",
        "physical therapy clinic Denver CO contact email",
        "commercial electrician Atlanta GA about us phone address",
        "veterinary clinic Miami FL contact email",
        "managed IT provider Dallas TX about us phone address",
        # United Kingdom
        "dental practice London UK contact email",
        "solicitors Manchester UK about us phone address",
        "private clinic Birmingham UK contact email",
        "HVAC services Leeds UK about us phone address",
        "roofing contractor Bristol UK contact email",
        "accountants Glasgow UK about us phone address",
        "physiotherapy clinic Liverpool UK contact email",
        "commercial electrician Edinburgh UK about us phone address",
        "veterinary practice Cardiff UK contact email",
        "IT support company Nottingham UK about us phone address",
        # Canada
        "dental clinic Toronto Ontario contact email",
        "law firm Vancouver BC about us phone address",
        "medical clinic Calgary Alberta contact email",
        "HVAC contractor Ottawa Ontario about us phone address",
        "roofing company Montreal Quebec contact email",
        "accounting firm Edmonton Alberta about us phone address",
        "physiotherapy clinic Winnipeg Manitoba contact email",
        "commercial electrician Halifax Nova Scotia about us phone address",
        "veterinary clinic Victoria BC contact email",
        "managed IT provider Saskatoon Saskatchewan about us phone address",
        # Australia
        "dental clinic Sydney NSW contact email",
        "law firm Melbourne VIC about us phone address",
        "medical clinic Brisbane QLD contact email",
        "HVAC contractor Perth WA about us phone address",
        "roofing company Adelaide SA contact email",
        "accounting firm Canberra ACT about us phone address",
        "physiotherapy clinic Hobart TAS contact email",
        "commercial electrician Darwin NT about us phone address",
        "veterinary clinic Newcastle NSW contact email",
        "IT support company Gold Coast QLD about us phone address",
        # United Arab Emirates
        "dental clinic Dubai UAE contact email",
        "law firm Abu Dhabi UAE about us phone address",
        "medical clinic Sharjah UAE contact email",
        "HVAC contractor Ajman UAE about us phone address",
        "roofing company Ras Al Khaimah UAE contact email",
        "accounting firm Fujairah UAE about us phone address",
        "physiotherapy clinic Al Ain UAE contact email",
        "commercial electrician Umm Al Quwain UAE about us phone address",
        "veterinary clinic Dubai UAE contact email",
        "IT support company Abu Dhabi UAE about us phone address",
    ]
    market_count = 5
    queries_per_market = 10
    batch_size = 10
    qualified = []
    qualified_keys = set()
    attempted_queries = 0
    for batch_index in range(5):
        # Each batch contains two queries from every market, rotating niches/cities.
        batch = [
            queries[market_index * queries_per_market + batch_index * 2 + offset]
            for market_index in range(market_count)
            for offset in range(2)
        ]
        try:
            candidates = discover_fn("||".join(batch)) or []
        except Exception as exc:
            attempted_queries += len(batch)
            if events is not None:
                events.append(
                    f"Emergency Hunter batch {batch_index + 1}/5 failed safely "
                    f"({type(exc).__name__}); continuing ({attempted_queries}/50 queries)."
                )
            continue
        attempted_queries += len(batch)
        for lead in candidates:
            if not isinstance(lead, dict):
                continue
            try:
                passes = passes_compliance_fn(lead)
            except Exception:
                passes = False
            if not passes:
                continue
            key = (
                str(lead.get("email", "")).strip().lower(),
                str(lead.get("domain", "")).strip().lower(),
            )
            if key not in qualified_keys:
                qualified_keys.add(key)
                qualified.append(lead)
        if events is not None:
            events.append(
                f"Emergency Hunter batch {batch_index + 1}/5 searched 10 queries across "
                "US, UK, Canada, Australia and UAE; "
                f"{len(qualified)} qualified lead(s) accumulated ({attempted_queries}/50 queries)."
            )
    if events is not None:
        events.append(
            f"Emergency Hunter completed {attempted_queries} queries across 5 markets; "
            f"{len(qualified)} qualified lead(s) returned for the normal dispatch pipeline."
        )
    return qualified


def archive_unqualified_lead(lead: dict, prospect_pool: list, crm_state: dict, reason: str, checked_at: Optional[str] = None) -> list:
    """Permanently move a compliance-failing prospect out of the active queue."""
    checked_at = checked_at or datetime.now(timezone.utc).isoformat()
    email_addr = str(lead.get("email", "")).strip().lower()
    domain = str(lead.get("domain", "")).strip().lower()
    reason = str(reason or "Compliance gate failed")
    lead.update({"status": "ARCHIVED_UNQUALIFIED", "archived_at": checked_at,
                 "archive_reason": reason, "is_eligible": False,
                 "outreach_ready": False, "outreach_readiness_reason": reason})
    archive = crm_state.setdefault("archived_unqualified", [])
    if not any(isinstance(x, dict) and str(x.get("email", "")).strip().lower() == email_addr
               and str(x.get("domain", "")).strip().lower() == domain for x in archive):
        archive.append(lead)
    return [x for x in (prospect_pool or []) if not (
        str(x.get("email", "")).strip().lower() == email_addr
        and str(x.get("domain", "")).strip().lower() == domain)]


def archive_stale_non_target_leads(prospect_pool: list, crm_state: dict, checked_at: Optional[str] = None) -> tuple:
    """Archive known directories and clearly non-approved country-code TLDs."""
    checked_at = checked_at or datetime.now(timezone.utc).isoformat()
    allowed_tlds = {"us", "uk", "ca", "au", "ae"}
    archive = crm_state.setdefault("archived_unqualified", [])
    archived_keys = {(str(x.get("email", "")).strip().lower(), str(x.get("domain", "")).strip().lower()) for x in archive if isinstance(x, dict)}
    kept, archived_count, reasons = [], 0, {}
    for lead in prospect_pool or []:
        if not isinstance(lead, dict):
            continue
        domain = str(lead.get("domain", "")).strip().lower().rstrip(".")
        email_addr = str(lead.get("email", "")).strip().lower()
        tld = domain.rsplit(".", 1)[-1] if domain else ""
        reason = ""
        if domain and _is_excluded_directory_result(domain, str(lead.get("business_name", "")), str(lead.get("search_snippet", ""))):
            reason = "Known directory, marketplace, or portal domain"
        elif len(tld) == 2 and tld.isalpha() and tld not in allowed_tlds:
            reason = f"Non-approved country-code TLD .{tld}"
        if not reason:
            kept.append(lead)
            continue
        lead.update({"status":"ARCHIVED_UNQUALIFIED", "qualification_status":"ARCHIVED_UNQUALIFIED", "archived_at":checked_at, "archive_reason":reason, "is_eligible":False, "outreach_ready":False, "dispatch_status":"NOT_DISPATCHABLE", "outreach_readiness_reason":reason})
        key = (email_addr, domain)
        if key not in archived_keys:
            archive.append(lead)
            archived_keys.add(key)
        archived_count += 1
        reasons[reason] = reasons.get(reason, 0) + 1
        print(f"[CRM ARCHIVE] {domain}: {reason}; removed from active pending queue.")
    crm_state["archived_unqualified"] = archive
    return kept, {"archived_this_cycle": archived_count, "archive_reasons": reasons}

def restore_compliance_pending_leads(
    crm_state: dict,
    prospect_pool: list,
    existing_emails: Optional[set] = None,
    existing_domains: Optional[set] = None,
    attempted_emails: Optional[set] = None,
    attempted_domains: Optional[set] = None,
    suppressed: Optional[set] = None,
) -> tuple:
    """Move prior compliance-held discoveries back to pending; never bypass the send gate."""
    blocked_emails = {
        str(value).strip().lower()
        for group in (existing_emails, attempted_emails, suppressed)
        for value in (group or set())
    }
    blocked_domains = {
        str(value).strip().lower()
        for group in (existing_domains, attempted_domains)
        for value in (group or set())
    }
    pool = [item for item in (prospect_pool or []) if isinstance(item, dict)]
    known = {
        (str(item.get("email", "")).strip().lower(), str(item.get("domain", "")).strip().lower())
        for item in pool
    }
    remaining_archive = []
    restored = 0
    for archived in crm_state.get("archived_unqualified", []) or []:
        if not isinstance(archived, dict) or archived.get("status") != "ARCHIVED_UNQUALIFIED":
            remaining_archive.append(archived)
            continue
        email_addr = str(archived.get("email", "")).strip().lower()
        domain = str(archived.get("domain", "")).strip().lower()
        key = (email_addr, domain)
        tld = domain.rsplit(".", 1)[-1] if domain else ""
        is_permanently_non_target = bool(domain) and (
            _is_excluded_directory_result(domain, str(archived.get("business_name", "")), str(archived.get("search_snippet", "")))
            or (len(tld) == 2 and tld.isalpha() and tld not in {"us", "uk", "ca", "au", "ae"})
        )
        if (
            not email_addr or not domain or key in known
            or email_addr in blocked_emails or domain in blocked_domains
            or is_permanently_non_target
            or archived.get("country_verification_expired") is True
            or archived.get("queue_reset_archived") is True
            or archived.get("run_cycle_archived") is True
        ):
            remaining_archive.append(archived)
            continue
        lead = copy.deepcopy(archived)
        technically_qualified = (
            lead.get("email_mx_verified") is True
            and lead.get("public_email_evidence") is True
        )
        lead.update({
            "status": "QUALIFIED" if technically_qualified else "PENDING_COMPLIANCE_REVIEW",
            "qualification_status": "QUALIFIED" if technically_qualified else "PENDING_EVIDENCE",
            "is_eligible": False,
            "outreach_ready": False,
            "eligibility_reason": "Rechecking current country and recipient compliance requirements",
            "requeued_from_compliance_archive_at": datetime.now(timezone.utc).isoformat(),
        })
        pool.append(lead)
        known.add(key)
        restored += 1
    crm_state["archived_unqualified"] = remaining_archive
    if restored:
        crm_state.setdefault("compliance_requeue_history", []).append({
            "restored": restored,
            "at": datetime.now(timezone.utc).isoformat(),
        })
    return pool, restored


def remove_prospect_from_pool(prospect_pool: list, email_addr: str, domain: str) -> list:
    """Remove a prospect from the pending queue after a confirmed successful send."""
    email_addr = str(email_addr or "").strip().lower()
    domain = str(domain or "").strip().lower()
    return [
        item for item in (prospect_pool or [])
        if not (
            str(item.get("email", "")).strip().lower() == email_addr
            or str(item.get("domain", "")).strip().lower() == domain
        )
    ]


def _mark_lead_processing_failure(lead: Any, exc: Exception, events: list) -> None:
    """Mark one malformed/failing CRM prospect for a later review without stopping the queue."""
    lead_id = str(lead.get("id", "")) if isinstance(lead, dict) else ""
    domain = str(lead.get("domain", "")) if isinstance(lead, dict) else ""
    if isinstance(lead, dict):
        lead["outreach_ready"] = False
        lead["dispatch_status"] = "PENDING_RETRY"
        lead["last_processing_error"] = type(exc).__name__
        lead["last_processing_error_at"] = datetime.now(timezone.utc).isoformat()
    events.append(
        f"Lead isolation: skipped one lead ({lead_id or domain or 'unknown'}); "
        f"{type(exc).__name__}; remaining CRM leads continue."
    )
    _notify_engine_error_shield(exc, f"CRM lead {lead_id or domain or 'unknown'}")


def _dispatch_safely(commander: EmailCommander, recipient: str, subject: str, body: str, events: list) -> bool:
    """Isolate a recipient-level dispatch error; never blindly retry ambiguous SMTP outcomes."""
    try:
        return bool(commander.dispatch_cold_email(recipient, subject, body))
    except Exception as exc:
        events.append(
            f"Closer isolated one recipient dispatch failure ({type(exc).__name__}); remaining queue continues."
        )
        return False


def _notify_isolated_error(step_name: str, exc: Exception, queued: int, total: int, events: list) -> None:
    """Record a bounded step failure and send a non-pinging Discord heads-up."""
    error_type = type(exc).__name__
    message = f"{step_name} isolated {error_type}; run continues; {max(0, queued)}/{max(0, total)} leads queued."
    events.append(message)
    print(f"[ENGINE SELF-HEALED] {message}")
    try:
        notify_engine_self_healed(step_name, error_type, queued, total)
    except Exception as alert_exc:
        events.append(f"Self-healed Discord alert delivery failed ({type(alert_exc).__name__}); workflow log retained.")



def _notify_engine_error_shield(exc: Exception, context: str = "main orchestrator") -> None:
    """Send a non-pinging Discord alert with a bounded traceback; never mask the original failure."""
    trace = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    frames = traceback.extract_tb(exc.__traceback__)
    frame = frames[-1] if frames else None
    location = f"{frame.filename}:{frame.lineno}" if frame else "unknown location"
    headline = (
        f"⚠️ ENGINE ERROR SHIELD: {type(exc).__name__} at {location}. "
        "Auto-recovered. Run continuing."
    )
    payload_text = f"{headline}\nContext: {context}\n{trace[-1450:]}"
    print(f"[ENGINE ERROR SHIELD] {headline}\\n{trace}")
    webhook = next((os.getenv(name, "").strip() for name in (
        "DISCORD_WEBHOOK_URL", "DISCORD_BOSS_WEBHOOK", "BOSS_DISCORD_WEBHOOK",
        "BOSS_DISCORD", "DEAL_LOCK_WEBHOOK"
    ) if os.getenv(name, "").strip()), "")
    if not webhook:
        print("[ENGINE ERROR SHIELD] Discord alert skipped: no webhook configured.")
        return
    request = urllib.request.Request(
        webhook,
        data=json.dumps({"content": payload_text[:1990], "allowed_mentions": {"parse": []}}).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Ummehiba-Engine-Error-Shield/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            print(f"[ENGINE ERROR SHIELD] Discord alert HTTP {response.status}.")
    except Exception as alert_exc:
        print(f"[ENGINE ERROR SHIELD] Discord delivery failed ({type(alert_exc).__name__}); traceback retained in workflow log.")


def _run_agency_cycle_impl() -> Dict[str, Any]:
    cycle_started_at = datetime.now(timezone.utc).isoformat()
    supervisor_events = []
    recovery = AgentRecoveryController(supervisor_events)
    for agent_name in recovery.AGENTS:
        recovery.observe(agent_name, "STARTED", "run health monitoring initialized")
    print("=" * 60)
    print("UMMEHIBA ENTERPRISES — AUTONOMOUS SALES CYCLE")
    print("=" * 60)

    guard = CryptoGuard()
    crm_state = guard.load_crm_state()
    # Permanent directory suppression: these are not direct commercial prospects.
    # Keep CRM suppression in lockstep with every discovery exclusion.
    # This prevents a directory/platform domain from re-entering via an older CRM row.
    permanent_excluded_domains = set(EXCLUDED_DIRECTORY_DOMAINS)
    suppressed_domains = crm_state.setdefault("suppressed_domains", [])
    for blocked_domain in permanent_excluded_domains:
        if blocked_domain not in {str(value).lower() for value in suppressed_domains}:
            suppressed_domains.append(blocked_domain)
    for lead in crm_state.get("leads", []):
        if not isinstance(lead, dict):
            continue
        lead_domain = str(lead.get("domain", "")).lower().removeprefix("www.")
        email_domain = str(lead.get("email", "")).lower().rsplit("@", 1)[-1]
        if lead_domain in permanent_excluded_domains or email_domain in permanent_excluded_domains:
            clearlyrated_match = lead_domain == "clearlyrated.com" or email_domain == "clearlyrated.com"
            lead.update({"status": "BOUNCED" if clearlyrated_match else "ARCHIVED_UNQUALIFIED",
                         "is_eligible": False, "outreach_ready": False,
                         "archive_reason": "Permanent directory/aggregator domain exclusion"})
            if clearlyrated_match:
                lead["bounce_reason"] = "Confirmed hard bounce: recipient mailbox does not exist"
    suppression_list = crm_state.setdefault("suppression_list", [])
    if "info@clearlyrated.com" not in {str(value).lower() for value in suppression_list}:
        suppression_list.append("info@clearlyrated.com")

    commander = EmailCommander()
    closer_ready = True
    if commander.audit_mode:
        recovery.observe("Closer", "HEALTHY", "audit mode; no live dispatch permitted")
    else:
        try:
            connectivity_ok = commander.verify_connectivity()
        except Exception as exc:
            connectivity_ok = False
            _notify_isolated_error("Closer preflight", exc, len(crm_state.get("prospect_pool", [])), len(crm_state.get("prospect_pool", [])), supervisor_events)
        if not connectivity_ok:
            closer_ready = False
            recovery.observe("Closer", "BLOCKED", "Gmail authentication failed; no live dispatch")
            supervisor_events.append("Closer preflight failed; live sends safely disabled for this run; Hunter and CRM processing continue.")
            if not any("Closer preflight" in item for item in supervisor_events):
                _notify_isolated_error("Closer", RuntimeError("Gmail connectivity preflight failed"), len(crm_state.get("prospect_pool", [])), len(crm_state.get("prospect_pool", [])), supervisor_events)
        else:
            recovery.observe("Closer", "HEALTHY", "Gmail SMTP/IMAP authentication verified")
    try:
        inbound_stats = process_inbound_replies(commander, crm_state)
    except Exception as exc:
        inbound_stats = {"replies_processed": 0, "qualified_replies": 0, "duplicates_skipped": 0, "auto_replies_sent": 0, "bounces_processed": 0}
        _notify_isolated_error("Closer inbound", exc, len(crm_state.get("prospect_pool", [])), len(crm_state.get("prospect_pool", [])), supervisor_events)
    print(f"[*] Inbound replies: {inbound_stats['replies_processed']} | Duplicates skipped: {inbound_stats['duplicates_skipped']}")

    # SerpApi is permanently disabled across lead and public-platform discovery.
    # Zero quota/account lookups: OSM/Nominatim, Overpass and DDG are the only providers.
    search_key_present = False
    month_key = datetime.now(timezone.utc).strftime("%Y-%m")
    monthly_cap = 0
    monthly_used = 0
    search_budget_remaining = 0
    run_lead_search = True
    lead_search_use_serpapi = False
    run_platform_search = True
    platform_search_use_serpapi = False
    searches_reserved_this_cycle = 0
    reported_serpapi_usage = 0
    reported_serpapi_cap = 0

    # Public platform buying signals are stored for human review only; the engine
    # never logs into platforms, sends DMs, or submits proposals automatically.
    try:
        platform_cursor = int(crm_state.get("platform_search_cursor", 0))
    except (TypeError, ValueError):
        platform_cursor = 0
    platform_signals = []
    if run_platform_search:
        try:
            platform_signals, next_platform_cursor = discover_platform_opportunities(
                platform_cursor, limit=5, use_serpapi=platform_search_use_serpapi
            )
            crm_state["platform_search_cursor"] = next_platform_cursor
        except Exception as exc:
            platform_signals = []
            _notify_isolated_error("Strategist platform research", exc, len(crm_state.get("prospect_pool", [])), len(crm_state.get("prospect_pool", [])), supervisor_events)
    platform_opportunities = crm_state.setdefault("platform_opportunities", [])
    known_opportunity_urls = {
        str(item.get("url", "")).strip()
        for item in platform_opportunities
        if isinstance(item, dict) and item.get("url")
    }
    new_platform_opportunities = []
    for opportunity in platform_signals:
        opportunity_url = str(opportunity.get("url", "")).strip()
        if opportunity_url and opportunity_url not in known_opportunity_urls:
            known_opportunity_urls.add(opportunity_url)
            platform_opportunities.append(opportunity)
            new_platform_opportunities.append(opportunity)
    crm_state["platform_opportunities"] = platform_opportunities[-1000:]

    existing_emails = {str(l.get("email", "")).strip().lower() for l in crm_state.get("leads", [])}
    existing_domains = {str(l.get("domain", "")).strip().lower() for l in crm_state.get("leads", []) if l.get("domain")}
    # Keep discovered but not-yet-contacted records in the encrypted CRM. Audit
    # runs must not discard the email/contact details after counting a domain.
    prospect_pool = crm_state.setdefault("prospect_pool", [])
    if not isinstance(prospect_pool, list):
        prospect_pool = []
        crm_state["prospect_pool"] = prospect_pool
    prospect_pool, forward_archived_count = archive_forward_only_stale_prospects(prospect_pool, crm_state)
    crm_state["prospect_pool"] = prospect_pool
    if forward_archived_count:
        print(f"[FORWARD-ONLY] Archived {forward_archived_count} pre-existing held prospect(s) as ARCHIVED_STALE; they will not be enriched or restored.")
    # New prospects are discovered below; all existing held records are now out of the active queue.
    # Persist an attempt ledger before SMTP dispatch: a crash after send must not
    # cause the same prospect to receive another first-contact email next cycle.
    outreach_attempts = crm_state.setdefault("outreach_attempts", [])
    attempted_emails = {
        str(item.get("email", "")).strip().lower()
        for item in outreach_attempts
        if isinstance(item, dict) and item.get("email")
    }
    attempted_domains = {
        str(item.get("domain", "")).strip().lower()
        for item in outreach_attempts
        if isinstance(item, dict) and item.get("domain")
    }
    # ARCHIVED_STALE is a permanent forward-only exclusion, not a retry queue.
    for stale_lead in crm_state.get("archived_stale", []):
        if not isinstance(stale_lead, dict):
            continue
        stale_email = str(stale_lead.get("email", "")).strip().lower()
        stale_domain = str(stale_lead.get("domain", "")).strip().lower()
        if stale_email:
            attempted_emails.add(stale_email)
        if stale_domain:
            attempted_domains.add(stale_domain)
    # Domain-level hard-bounce and directory suppressions must block every
    # mailbox and every queued record on that domain, not just one address.
    attempted_domains.update(
        str(value).strip().lower().removeprefix("www.")
        for value in crm_state.get("suppressed_domains", [])
        if str(value).strip()
    )
    suppressed = {str(x).strip().lower() for x in crm_state.get("suppression_list", [])}
    queries = ""
    if run_lead_search:
        query_catalog = [
            "dental orthodontic practices New York NY official website public contact",
            "cosmetic surgery clinics Los Angeles CA official website public contact",
            "commercial law firms Chicago IL official website public contact",
            "private medical practices Houston TX official website public contact",
            "commercial contractors Phoenix AZ official website public contact",
            "dental clinics Dallas TX official website public contact",
            "cosmetic surgery practices Miami FL official website public contact",
            "commercial law firms Atlanta GA official website public contact",
            "dental orthodontic practices London UK official website public contact",
            "cosmetic surgery clinics Birmingham UK official website public contact",
            "commercial law firms Manchester UK official website public contact",
            "private medical practices Leeds UK official website public contact",
            "commercial contractors Glasgow UK official website public contact",
            "dental practices Bristol UK official website public contact",
            "dental orthodontic practices Toronto Canada official website public contact",
            "cosmetic surgery clinics Vancouver Canada official website public contact",
            "commercial law firms Montreal Canada official website public contact",
            "private medical practices Calgary Canada official website public contact",
            "commercial contractors Ottawa Canada official website public contact",
            "dental orthodontic practices Sydney Australia official website public contact",
            "cosmetic surgery clinics Melbourne Australia official website public contact",
            "commercial law firms Brisbane Australia official website public contact",
            "private medical practices Perth Australia official website public contact",
            "dental clinics Dubai UAE official website public contact",
            "commercial law firms Abu Dhabi UAE official website public contact",
        ]
        try:
            search_cursor = int(crm_state.get("lead_search_cursor", 0)) % len(query_catalog)
        except (TypeError, ValueError):
            search_cursor = 0
        selected_queries = [
            query_catalog[(search_cursor + offset) % len(query_catalog)]
            for offset in range(3)
        ]
        queries = "||".join(selected_queries)
        crm_state["lead_search_cursor"] = (search_cursor + 3) % len(query_catalog)
        print(f"[HUNTER DISCOVERY] five-country commercial niches selected: {', '.join(selected_queries)}.")
    try:
        # Permit at most two first-contact attempts per scheduled cycle. The independent
        # rolling sender-reputation cap (normally 24/24h, lower when quality degrades)
        # remains the hard global ceiling. Never force-fill the cycle.
        cycle_cap = max(1, min(int(os.getenv("MAX_SENDS_PER_CYCLE", "2")), 2))
    except ValueError:
        cycle_cap = 1
    # Derive the rolling 24-hour ceiling from 30-day sender outcomes.
    # Poor bounce/opt-out rates prevent reputation-based ramp-up; the rolling cap remains enforced below.
    ghost_bounces_reset = reconcile_ghost_bounces(outreach_attempts, crm_state.get("leads", []), crm_state=crm_state)
    suppressed = {str(x).strip().lower() for x in crm_state.get("suppression_list", [])}
    if crm_state.get("bounce_suppressed_this_cycle"):
        print(f"[BOUNCE ISOLATION] Permanently suppressed {crm_state['bounce_suppressed_this_cycle']} recipient(s); other leads continue through independent gates.")
    if ghost_bounces_reset:
        print(f"[BOUNCE RECONCILIATION] Reset {ghost_bounces_reset} legacy/unverified ghost bounce record(s).")
    probation_state = crm_state.setdefault("email_probation", {"phase": 1, "consecutive_clean_runs": 0})
    ramp_status = evaluate_email_ramp(
        outreach_attempts,
        crm_state.get("leads", []),
        probation_state=probation_state,
        current_bounce_count=inbound_stats.get("bounces_processed", 0),
    )
    attempts_last_24h = rolling_attempts_in_last_24h(outreach_attempts)
    quota_snapshot = summarize_attempt_quota(
        outreach_attempts,
        max_per_run=2,
        run_id=os.getenv("GITHUB_RUN_ID", "local"),
    )
    try:
        configured_daily_cap = max(1, min(int(os.getenv("DAILY_EMAIL_CAP", "24")), 24))
    except (TypeError, ValueError):
        configured_daily_cap = 24
    # Keep the deliverability protective cap authoritative when quality degrades.
    daily_limit = min(configured_daily_cap, int(ramp_status["daily_cap"]))
    daily_remaining = max(0, daily_limit - attempts_last_24h)
    cycle_cap = min(cycle_cap, daily_remaining)
    print(
        "[EMAIL QUOTA] "
        f"rolling={quota_snapshot['attempts_last_24h']}/{daily_limit} "
        f"remaining={daily_remaining}; "
        f"same_run={quota_snapshot['same_run_attempts']}/2; "
        f"status_counts={quota_snapshot['attempt_status_counts']}"
    )
    # Share the per-workflow-run first-contact ceiling with inbound proposal sends.
    current_run_id = os.getenv("GITHUB_RUN_ID", "local")
    prior_run_attempts = [item for item in outreach_attempts if isinstance(item, dict)
                           and str(item.get("workflow_run_id", "")) == current_run_id
                           and item.get("status") in {"ATTEMPTING", "SENT", "FAILED"}]
    cycle_cap = min(cycle_cap, max(0, 2 - len(prior_run_attempts)))
    # Use the same fail-closed quota calculation as the outbound email policy.
    # This shares the live CRM rolling-window and same-run reservation ledger.
    try:
        cycle_cap = min(cycle_cap, available_run_slots(max_per_run=2))
    except Exception as exc:
        cycle_cap = 0
        supervisor_events.append(
            f"Hunter refill blocked: shared email quota could not be verified ({type(exc).__name__}); fail-closed."
        )

    pitched_this_cycle = 0
    send_attempts_this_cycle = 0
    prospects_reviewed_this_cycle = 0
    compliance_skips_this_cycle = 0
    compliance_skip_reasons = {}
    # Bounded same-run recovery rotates through all five approved commercial markets.
    # It never loops indefinitely or treats a business address as marketing consent.
    recovery_queries = [
        "dental practices New York NY official website public contact",
        "cosmetic surgery London UK official website public contact",
        "commercial law firms Toronto Canada official website public contact",
        "private medical practices Sydney Australia official website public contact",
        "commercial contractors Dubai UAE official website public contact",
        "dental practices Chicago IL official website public contact",
        "cosmetic surgery Manchester UK official website public contact",
        "commercial law firms Vancouver Canada official website public contact",
        "private medical practices Melbourne Australia official website public contact",
        "commercial contractors Abu Dhabi UAE official website public contact",
    ]
    try:
        recovery_cursor = int(crm_state.get("lead_search_cursor", 0)) % len(recovery_queries)
    except (TypeError, ValueError):
        recovery_cursor = 0
    rotated_queries = [recovery_queries[(recovery_cursor + offset) % len(recovery_queries)] for offset in range(len(recovery_queries))]
    def _passes_discovery_compliance(lead):
        return (
            lead.get("country_verified") is True
            and str(lead.get("country_code") or lead.get("country") or "").upper() in {"US", "GB", "CA", "AU", "AE"}
            and check_outreach_compliance(lead)[0]
        )
    discovery_stats = {"discovered_count": 0, "mx_valid_count": 0}
    def _discover_query(query):
        batch = discover_with_fallback(
            lambda: discover_verified_leads(query=query, limit=8, use_serpapi=lead_search_use_serpapi),
            lambda: discover_verified_leads(query=query, limit=8, use_serpapi=False),
            supervisor_events, "Hunter"
        )
        discovery_stats["discovered_count"] += sum(1 for item in batch if isinstance(item, dict))
        discovery_stats["mx_valid_count"] += sum(
            1 for item in batch if isinstance(item, dict) and item.get("email_mx_verified") is True
        )
        # Explain why search results do not become dispatch-ready, without
        # logging prospect email addresses or weakening any compliance gate.
        reasons = {}
        for candidate in batch:
            if not isinstance(candidate, dict):
                continue
            if candidate.get("country_verified") is not True:
                reason = "country_unverified"
            else:
                passed, reason_text = check_outreach_compliance(candidate)
                reason = "compliance_passed" if passed else str(reason_text or "compliance_blocked").replace(" ", "_")[:90]
            reasons[reason] = reasons.get(reason, 0) + 1
        if batch:
            summary = ", ".join(f"{key}={value}" for key, value in sorted(reasons.items()))
            supervisor_events.append(f"Hunter evidence diagnostics: {len(batch)} contact record(s); {summary}.")
        else:
            supervisor_events.append("Hunter evidence diagnostics: provider returned no contact records with public same-domain email plus valid MX.")
        compliant_batch = [candidate for candidate in batch if isinstance(candidate, dict) and _passes_discovery_compliance(candidate)]
        rejected_count = max(0, len(batch) - len(compliant_batch))
        if rejected_count:
            supervisor_events.append(f"Hunter discarded {rejected_count} candidate(s) before CRM queueing: compliance gate not passed.")
        return compliant_batch
    try:
        leads_discovered = recover_until_compliant(
            rotated_queries, _discover_query, _passes_discovery_compliance,
            target=2, max_queries=5, events=supervisor_events, label="Hunter recovery"
        ) if run_lead_search else []
        if run_lead_search and not leads_discovered:
            supervisor_events.append("HUNTER DRY CYCLE: all five rotated queries returned no compliant candidates; next scheduled run will rotate fresh parameters.")
            try:
                notify_engine_self_healed("Hunter dry cycle", "EmptyResults", len(prospect_pool), len(prospect_pool))
            except Exception as alert_exc:
                supervisor_events.append(f"Hunter dry-cycle Discord alert failed ({type(alert_exc).__name__}); event retained in workflow logs.")
    except Exception as exc:
        leads_discovered = []
        _notify_isolated_error("Hunter", exc, len(crm_state.get("prospect_pool", [])), len(crm_state.get("prospect_pool", [])), supervisor_events)
    crm_state["lead_search_cursor"] = (recovery_cursor + 3) % len(recovery_queries)
    osm_discoveries = discover_with_fallback(
        lambda: discover_osm_b2b_leads(limit=10), lambda: [],
        supervisor_events, "Nominatim"
    )
    discovery_stats["discovered_count"] += sum(1 for item in osm_discoveries if isinstance(item, dict))
    discovery_stats["mx_valid_count"] += sum(
        1 for item in osm_discoveries if isinstance(item, dict) and item.get("email_mx_verified") is True
    )
    osm_compliant = [lead for lead in osm_discoveries if isinstance(lead, dict) and _passes_discovery_compliance(lead)]
    if osm_discoveries and not osm_compliant:
        supervisor_events.append(f"Nominatim returned {len(osm_discoveries)} candidate(s), but 0 passed compliance; none queued.")
    leads_discovered.extend(osm_compliant)
    recovery.observe(
        "Hunter",
        "HEALTHY" if leads_discovered else "DEGRADED",
        f"{len(leads_discovered)} sourced candidate(s); discovery gates unchanged"
    )
    discovered_count = discovery_stats["discovered_count"]
    mx_valid_count = discovery_stats["mx_valid_count"]
    if cycle_cap <= 0:
        supervisor_events.append("No first-contact email slots available this cycle; Hunter discovery, platform research and CRM requalification continue.")
    elif discovered_count == 0:
        supervisor_events.append("Hunter found 0 compliant leads; safely exiting without bypassing MX, country, consent/LIA, or suppression checks.")
    # Add every newly discovered contact to the encrypted pending queue once.
    # The queue survives AUDIT_ONLY runs and can be reconsidered after approval.
    prospect_pool, compliance_restored = restore_compliance_pending_leads(
        crm_state, prospect_pool, existing_emails, existing_domains,
        attempted_emails, attempted_domains, suppressed
    )
    if compliance_restored:
        print(f"[CRM QUEUE] Restored {compliance_restored} previously compliance-held lead(s) to pending review.")
    # Recover leads that an older cycle incorrectly auto-archived without dispatch.
    # They re-enter pending review only; every country, corporate, consent/LIA,
    # website, personalization and send gate is evaluated again.
    prospect_pool, restored_cycle_archives = restore_cycle_archived_prospects(
        crm_state, prospect_pool, existing_emails, existing_domains, suppressed
    )
    if restored_cycle_archives:
        print(f"[CRM QUEUE RESTORE] Reinstated {restored_cycle_archives} previously auto-archived undispatched lead(s) for fresh verification.")
    archived_keys = {
        (str(x.get("email", "")).strip().lower(), str(x.get("domain", "")).strip().lower())
        for x in crm_state.get("archived_unqualified", [])
        if isinstance(x, dict) and not x.get("rediscovery_allowed")
    }
    leads_discovered = [x for x in leads_discovered if
        (str(x.get("email", "")).strip().lower(), str(x.get("domain", "")).strip().lower()) not in archived_keys]
    prospect_pool = [x for x in prospect_pool if
        (str(x.get("email", "")).strip().lower(), str(x.get("domain", "")).strip().lower()) not in archived_keys]
    prospect_pool = merge_discovered_prospects(
        prospect_pool, leads_discovered, existing_emails, existing_domains, suppressed
    )
    prospect_pool, queue_repair = sanitize_pending_queue(prospect_pool)
    crm_state["prospect_pool"] = prospect_pool
    if queue_repair["duplicates_merged"] or queue_repair["malformed"]:
        supervisor_events.append(
            "CRM queue sanitization: "
            f"{queue_repair['duplicates_merged']} exact duplicate(s) merged; "
            f"{queue_repair['malformed']} malformed item(s) skipped; "
            f"{queue_repair['retained']} valid record(s) retained."
        )
    prospect_pool, archive_stats = archive_stale_non_target_leads(prospect_pool, crm_state)
    crm_state["prospect_pool"] = prospect_pool
    if archive_stats["archived_this_cycle"]:
        print(f"[CRM ARCHIVE] Archived {archive_stats['archived_this_cycle']} stale/non-target lead(s): {archive_stats['archive_reasons']}")

    # Refill the queue from all five approved markets when no current candidate passes compliance.
    if not queue_has_eligible_compliant_candidate(
        prospect_pool, existing_emails, existing_domains,
        attempted_emails, attempted_domains, suppressed
    ):
        def _emergency_candidate_passes(lead):
            return (
                lead.get("country_verified") is True
                and str(lead.get("country_code") or lead.get("country") or "").upper()
                    in {"US", "GB", "CA", "AU", "AE"}
                and check_outreach_compliance(lead)[0]
                and (str(lead.get("email", "")).strip().lower(),
                     str(lead.get("domain", "")).strip().lower()) not in archived_keys
                and str(lead.get("email", "")).strip().lower() not in existing_emails
                and str(lead.get("email", "")).strip().lower() not in attempted_emails
                and str(lead.get("email", "")).strip().lower() not in suppressed
                and str(lead.get("domain", "")).strip().lower() not in existing_domains
                and str(lead.get("domain", "")).strip().lower() not in attempted_domains
                and not _is_excluded_directory_result(
                    str(lead.get("domain", "")), str(lead.get("business_name", "")),
                    str(lead.get("search_snippet", ""))
                )
            )
        fresh_targets = emergency_discover_compliant_leads(
            lambda query: discover_verified_leads(
                query=query, limit=10, use_serpapi=False, include_osm=False
            ),
            _emergency_candidate_passes,
            supervisor_events,
        )
        discovery_stats["discovered_count"] += sum(1 for item in fresh_targets if isinstance(item, dict))
        discovery_stats["mx_valid_count"] += sum(
            1 for item in fresh_targets if isinstance(item, dict) and item.get("email_mx_verified") is True
        )
        leads_discovered.extend(fresh_targets)
        prospect_pool = merge_discovered_prospects(
            prospect_pool, fresh_targets, existing_emails, existing_domains, suppressed
        )
        crm_state["prospect_pool"] = prospect_pool
        print(f"[FRESH DISCOVERY] Keyless approved-market refill completed; verified corporate prospects added: {len(fresh_targets)}.")

    # Revisit technically qualified MX + public-email prospects every cycle.
    # Bound address lookups to respect Nominatim's public-service rate limits.
    try:
        country_refresh_cap = max(1, min(int(os.getenv("MAX_COUNTRY_LOOKUPS_PER_CYCLE", "26")), 26))
    except (TypeError, ValueError):
        country_refresh_cap = 26
    country_refreshes_this_cycle = 0
    # Explicitly account for the pre-existing held CRM queue. Every record is
    # rechecked below against current OSM, DNS-MX, suppression and country policy;
    # missing consent/LIA or identity evidence remains held (never auto-waived).
    held_before_recheck = sum(
        1 for item in prospect_pool
        if isinstance(item, dict)
        and str(item.get("status", "")).upper() not in {"PITCHED", "ARCHIVED_UNQUALIFIED"}
        and (item.get("is_eligible") is False or item.get("outreach_ready") is False
             or item.get("dispatch_status") in {"PENDING_COMPLIANCE_REVIEW", "HELD"})
    )
    print(f"[CRM REQUALIFICATION] Rechecking {held_before_recheck} previously held prospect(s); consent/LIA and all legal gates remain mandatory.")
    # Normalize older CRM records before selecting the two highest-priority candidates.
    for queued_lead in prospect_pool:
        if isinstance(queued_lead, dict):
            queued_lead["qualification_status"] = (
                "QUALIFIED"
                if queued_lead.get("email_mx_verified") is True
                and queued_lead.get("public_email_evidence") is True
                else "PENDING_EVIDENCE"
            )
    prospect_pool.sort(key=lambda item: (
        0 if isinstance(item, dict) and item.get("qualification_status") == "QUALIFIED" else 1,
        0 if isinstance(item, dict) and item.get("country_verified") is True else 1,
        str(item.get("crm_queued_at", "")) if isinstance(item, dict) else "",
    ))
    # Rotate the bounded Nominatim refresh window so transient failures do not pin the same records.
    if prospect_pool:
        try:
            refresh_cursor = int(crm_state.get("country_refresh_cursor", 0)) % len(prospect_pool)
        except (TypeError, ValueError):
            refresh_cursor = 0
        prospect_pool = prospect_pool[refresh_cursor:] + prospect_pool[:refresh_cursor]
        crm_state["country_refresh_cursor"] = (refresh_cursor + country_refresh_cap) % len(prospect_pool)
        crm_state["prospect_pool"] = prospect_pool
    for lead in list(prospect_pool):
        try:
            current_status = None
            email = None
            email_addr = None
            domain = None
            mx_status = None
            recipient = None
            lead_id = None
            if not isinstance(lead, dict) or str(lead.get("status", "")).upper() == "ARCHIVED_UNQUALIFIED":
                continue
            # Initialize all per-lead values before any branch references them.
            # Older CRM records may omit status/domain/email; defaults keep the
            # requalification pass isolated and deterministic.
            current_status = str(lead.get("status", "")).upper()
            email = str(lead.get("email", "")).strip().lower()
            email_addr = email
            domain = str(lead.get("domain", "")).strip().lower()
            # Enrich held prospects from their own public website before re-running
            # the unchanged country/compliance gates. Enrichment adds evidence only;
            # it never changes eligibility or status by itself.
            if (
                current_status in {"PENDING_COMPLIANCE_REVIEW", "HELD"}
                or lead.get("is_eligible") is False
                or lead.get("outreach_ready") is False
            ):
                try:
                    enrichment = enrich_lead_public_profile(lead)
                    if enrichment.get("pages_checked"):
                        print(
                            f"[LEAD ENRICHMENT] {domain}: checked {len(enrichment['pages_checked'])} public page(s); "
                            f"fields={','.join(enrichment.get('fields_found', [])) or 'none'}; compliance gates unchanged."
                        )
                except Exception as exc:
                    print(f"[LEAD ENRICHMENT] {domain}: isolated website enrichment failure ({type(exc).__name__}); retained for retry.")
            # Restore internally consistent OSM country metadata before any retry/TTL
            # decision so a valid persisted mapped-place record is not re-geocoded.
            _restore_verified_osm_geo_metadata(lead)
            # Re-read fields after evidence restoration in case normalization changed them.
            email_addr = str(lead.get("email", "")).strip().lower()
            domain = str(lead.get("domain", "")).strip().lower()
            current_status = str(lead.get("status", "")).upper()
            if current_status in {"INVALID_LEAD", "BOUNCED_SUPPRESSED", "OPTED_OUT", "SUPPRESSED", "DO_NOT_CONTACT"}:
                continue
            # Independent per-recipient preflight: a malformed address, missing MX,
            # or suppression hit is isolated and the loop proceeds to the next lead.
            if not STRICT_EMAIL_RE.fullmatch(email_addr) or not is_valid_email_and_mx(email_addr, check_dns=True):
                lead.update({
                    "status": "INVALID_LEAD",
                    "qualification_status": "INVALID_LEAD",
                    "is_eligible": False,
                    "outreach_ready": False,
                    "dispatch_status": "INVALID_LEAD",
                    "outreach_readiness_reason": "Strict recipient syntax or live DNS MX preflight failed",
                    "invalidated_at": datetime.now(timezone.utc).isoformat(),
                })
                print(f"[LEAD ISOLATION] Invalid RFC/email MX preflight; skipped one recipient and continued: {domain or 'unknown-domain'}.")
                continue
            lead["email_mx_verified"] = True
            if email_addr in suppressed or domain in {
                str(value).strip().lower().removeprefix("www.")
                for value in crm_state.get("suppressed_domains", [])
            }:
                lead.update({
                    "status": "BOUNCED_SUPPRESSED" if email_addr in suppressed else "SUPPRESSED",
                    "is_eligible": False,
                    "outreach_ready": False,
                    "dispatch_status": "SUPPRESSED",
                    "outreach_readiness_reason": "Central suppression preflight blocked this recipient",
                })
                print(f"[LEAD ISOLATION] Suppression preflight blocked one recipient; continuing queue: {domain}.")
                continue
            if (
                lead.get("email_mx_verified") is not True
                or lead.get("public_email_evidence") is not True
                or not email_addr
                or not domain
                or email_addr in existing_emails
                or email_addr in attempted_emails
                or email_addr in suppressed
                or domain in existing_domains
                or domain in attempted_domains
            ):
                continue
            # Review every eligible CRM candidate in this cycle before applying the
            # dispatch cap. This lets previously held leads be re-evaluated even when
            # the top candidates already fill the live-send allowance.
            prospects_reviewed_this_cycle += 1
            if lead.get("email_mx_verified") is True and lead.get("public_email_evidence") is True:
                lead["qualification_status"] = "QUALIFIED"
                if not lead.get("country_verified") and country_refreshes_this_cycle < country_refresh_cap:
                    try:
                        refreshed_country = retry_transient(
                            lambda: refresh_public_country_evidence(
                                domain,
                                lead.get("public_business_address", ""),
                                lead.get("structured_country", ""),
                            ),
                            label=f"Country geocoding {domain}",
                            attempts=3,
                            events=supervisor_events,
                        )
                    except Exception as exc:
                        refreshed_country = {}
                        supervisor_events.append(
                            f"Country geocoding {domain}: bounded retry exhausted ({type(exc).__name__}); "
                            "lead retained pending; country verification gate remains closed."
                        )
                    country_refreshes_this_cycle += 1
                    _apply_country_refresh_result(lead, refreshed_country)
                    verification_outcome = str(refreshed_country.get("verification_outcome", ""))
                    if record_country_verification_attempt(lead, verification_outcome):
                        prospect_pool = archive_unqualified_lead(
                            lead, prospect_pool, crm_state,
                            "Country verification failed after 2 definitive attempts; archived by verification TTL."
                        )
                        lead["country_verification_expired"] = True
                        lead["qualification_status"] = "ARCHIVED_UNQUALIFIED"
                        print(f"[CRM TTL ARCHIVE] {domain}: two definitive country verification failures; removed from active queue.")
                        crm_state["prospect_pool"] = prospect_pool
                        continue
            _restore_verified_osm_geo_metadata(lead)
            verified_country = str(lead.get("country_code") or lead.get("country") or "").strip().upper()
            verified_country = {
                "UNITED STATES": "US", "UNITED STATES OF AMERICA": "US",
                "UNITED KINGDOM": "GB", "GREAT BRITAIN": "GB",
                "CANADA": "CA", "AUSTRALIA": "AU",
                "UNITED ARAB EMIRATES": "AE", "UAE": "AE",
            }.get(verified_country, verified_country)
            country_gate_reason = _country_gate_reason(lead, verified_country)
            if country_gate_reason:
                compliant, compliance_reason = False, country_gate_reason
            else:
                try:
                    compliant, compliance_reason = check_outreach_compliance(lead)
                except Exception as exc:
                    compliant, compliance_reason = False, f"Compliance preflight transient failure ({type(exc).__name__}); retry next cycle"
            checked_at = datetime.now(timezone.utc).isoformat()
            country_evidence = lead.get("country_evidence") if isinstance(lead.get("country_evidence"), dict) else {}
            lead["is_eligible"] = bool(compliant)
            lead["qualification_status"] = "QUALIFIED"
            lead["eligibility_checked_at"] = checked_at
            lead["eligibility_reason"] = compliance_reason
            lead["eligibility_audit"] = {
                "checked_at": checked_at,
                "compliance_passed": bool(compliant),
                "compliance_reason": compliance_reason,
                "country": lead.get("country") or lead.get("country_code", ""),
                "country_verified": bool(lead.get("country_verified")),
                "country_source": lead.get("country_source", ""),
                "country_evidence": country_evidence,
                "subscriber_type": lead.get("subscriber_type", ""),
                "lia_status": (lead.get("legitimate_interests_assessment") or {}).get("status", "")
                    if isinstance(lead.get("legitimate_interests_assessment"), dict) else "",
                "consent_evidence_recorded": bool(lead.get("consent_evidence")),
            }
            lead["outreach_ready"] = False
            lead["outreach_readiness_reason"] = compliance_reason if not compliant else "Awaiting website and AI draft checks"
            if not compliant:
                compliance_skips_this_cycle += 1
                compliance_skip_reasons[compliance_reason] = compliance_skip_reasons.get(compliance_reason, 0) + 1
                lead["status"] = "PENDING_COMPLIANCE_REVIEW"
                lead["compliance_hold_reason"] = compliance_reason
                lead["compliance_hold_at"] = checked_at
                lead["is_eligible"] = False
                lead["outreach_ready"] = False
                lead["outreach_readiness_reason"] = compliance_reason
                crm_state["prospect_pool"] = prospect_pool
                print(f"[LEAD HELD] Kept in encrypted CRM pending queue; no email sent: {domain} ({compliance_reason}).")
                continue
            # Eligibility means the configured compliance gate passed; it is not a
            # legal opinion or a substitute for country-specific human review.
            try:
                audit_res = audit_website(domain)
            except Exception as exc:
                lead["status"] = "PENDING_AUDIT_RETRY"
                lead["outreach_ready"] = False
                lead["dispatch_status"] = "PENDING_AUDIT_RETRY"
                lead["outreach_readiness_reason"] = f"Isolated website audit failure ({type(exc).__name__}); retry next cycle"
                print(f"[LEAD ISOLATION] Website audit failed for {domain}; continuing with next lead.")
                continue
            lead["website_audit_checked_at"] = datetime.now(timezone.utc).isoformat()
            lead["website_reachable"] = bool(audit_res.get("reachable"))
            lead["audit_quality_issues"] = list(audit_res.get("audit_quality_issues") or [])
            lead["audit_summary"] = str(audit_res.get("audit_summary", ""))[:500]
            if not audit_res.get("outreach_qualifies", audit_res.get("reachable")):
                lead["status"] = "PENDING_AUDIT_RETRY"
                lead["outreach_readiness_reason"] = "Website is temporarily unreachable; retry on a later cycle"
                print(f"[LEAD HELD] Website unreachable; kept pending for audit retry: {domain}")
                continue
            if lead["audit_quality_issues"]:
                print(f"[AUDIT FINDINGS] {domain}: {', '.join(lead['audit_quality_issues'])}; retained as an outreach opportunity.")
            try:
                pitch = generate_pitch(lead, audit_res)
            except Exception as exc:
                pitch = {"sendable": False, "ai_generated": False, "pitch_source": "recovery_blocked"}
                supervisor_events.append(
                    f"Strategist: draft generation failed ({type(exc).__name__}); lead retained; dispatch blocked."
                )
            recovery.observe(
                "Strategist",
                "HEALTHY" if pitch.get("sendable") else "DEGRADED",
                "validated draft available" if pitch.get("sendable") else "draft unavailable; no dispatch"
            )
            lead["ai_personalization_generated"] = bool(pitch.get("ai_generated"))
            if not pitch.get("sendable"):
                lead["outreach_readiness_reason"] = "No validated Gemini or deterministic evidence-based pitch available"
                print(f"[LEAD SKIPPED] No validated pitch available; dispatch blocked for {domain}.")
                continue
            lead["pitch_source"] = str(pitch.get("pitch_source", "unknown"))
            lead["pitch_tier"] = str(pitch.get("tier", ""))[:160]
            if not pitch.get("ai_generated"):
                print(f"[PITCH FALLBACK] Gemini unavailable/rejected; deterministic audit-backed pitch selected for {domain}.")
            lead["outreach_ready"] = True
            lead["status"] = "READY_FOR_DISPATCH"
            if not commander.audit_mode and not closer_ready:
                lead["dispatch_status"] = "READY_FOR_DISPATCH"
                lead["outreach_readiness_reason"] = "SMTP preflight unavailable; safely retained for next cycle"
                continue
            lead["dispatch_status"] = "READY_FOR_DISPATCH"
            lead["outreach_ready_at"] = datetime.now(timezone.utc).isoformat()
            lead["outreach_readiness_reason"] = "Verified country evidence, compliance, website, and personalized-draft checks passed"
            if not commander.audit_mode and send_attempts_this_cycle >= cycle_cap:
                # Keep the fully qualified lead ready for a later cycle; never exceed
                # the per-run cap, and continue re-evaluating the remaining CRM queue.
                lead["dispatch_status"] = "READY_FOR_DISPATCH"
                print(f"[CYCLE CAP] {domain} passed all gates and remains READY_FOR_DISPATCH; send cap {cycle_cap} reached.")
                continue
            attempt = None
            if not commander.audit_mode:
                attempt = {
                    "email": email_addr,
                    "domain": domain,
                    "source_url": lead.get("source_url", ""),
                    "status": "ATTEMPTING",
                    "attempted_at": datetime.now(timezone.utc).isoformat(),
                    "message_id": "",
                }
                outreach_attempts.append(attempt)
                send_attempts_this_cycle += 1
                attempted_emails.add(email_addr)
                attempted_domains.add(domain)
                # Save before sending so retries/crashes cannot silently duplicate outreach.
                guard.save_crm_state(crm_state)

            # Space live SMTP attempts by at least two minutes. This throttle is deliberately
            # separate from deduplication, MX, suppression, and compliance gates; none are bypassed.
            # Count failed/ambiguous attempts too, and never blindly retry SMTP.
            if not commander.audit_mode and (send_attempts_this_cycle > 1 or prior_run_attempts):
                print("[SEND THROTTLE] Waiting 120 seconds before the next live email attempt.")
                try:
                    throttle_seconds = max(120, min(int(os.getenv("THROTTLE_SECONDS", "120")), 3600))
                except (TypeError, ValueError):
                    throttle_seconds = 120
                time.sleep(throttle_seconds)
            # SMTP dispatch is intentionally never auto-retried: an ambiguous network
            # failure could have been accepted remotely and a retry could duplicate mail.
            success = _dispatch_safely(
                commander, email_addr, pitch["subject"], pitch["body"], supervisor_events
            )
            recovery.observe(
                "Closer",
                "HEALTHY" if success else "DEGRADED",
                "SMTP accepted dispatch" if success and not commander.audit_mode
                else "audit simulation only" if success
                else "dispatch failed; no blind SMTP retry"
            )
            # Audit simulations are never recorded as real sends or real leads.
            if success and not commander.audit_mode:
                sent_at = datetime.now(timezone.utc).isoformat()
                attempt["message_id"] = str(getattr(commander, "last_message_id", "") or "")
                attempt["status"] = "SENT"
                attempt["sent_at"] = sent_at
                lead["status"] = "PITCHED"
                lead["dispatch_status"] = "SENT"
                if os.getenv("AUTOMATED_TESTS", "").strip().lower() == "true":
                    print("[TEST SMTP MOCKED] SMTP dispatch was intercepted by the automated-test transport guard.")
                else:
                    print(f"[LIVE EMAIL SENT] {email_addr} | Message-ID: {attempt['message_id'] or 'not-returned-by-SMTP-library'}")
                lead["audit_score"] = audit_res.get("performance_score", 0)
                lead["pitched_at"] = sent_at
                crm_state.setdefault("leads", []).append(lead)
                existing_emails.add(email_addr)
                prospect_pool = remove_prospect_from_pool(prospect_pool, email_addr, domain)
                crm_state["prospect_pool"] = prospect_pool
                pitched_this_cycle += 1
            elif not success and not commander.audit_mode:
                attempt["status"] = "FAILED"
                attempt["failed_at"] = datetime.now(timezone.utc).isoformat()
                lead["dispatch_status"] = "DISPATCH_FAILED"
                lead["status"] = "DISPATCH_FAILED"
                _notify_isolated_error("Closer dispatch", RuntimeError("SMTP dispatch returned failure"), len(prospect_pool), len(prospect_pool), supervisor_events)
            elif success:
                print(f"[AUDIT ONLY] Would contact {email_addr}; no CRM send record created.")


        except Exception as exc:
            _mark_lead_processing_failure(lead, exc, supervisor_events)
            continue

    # Keep every undispatched prospect in the encrypted queue. A cycle ending,
    # missing country evidence, a temporary lookup failure, or a failed AI draft
    # is not grounds for deletion. Only explicit TTL/stale/opt-out/archive rules
    # may remove a lead; all retained leads must pass every gate again next run.
    prospect_pool = [
        item for item in prospect_pool
        if isinstance(item, dict) and str(item.get("status", "")).upper() != "ARCHIVED_UNQUALIFIED"
    ]
    crm_state["prospect_pool"] = prospect_pool
    retained_pending = len(prospect_pool)
    if retained_pending:
        print(f"[CRM QUEUE RETAIN] Preserved {retained_pending} undispatched prospect(s) for next-cycle verification.")

    metrics = crm_state.setdefault("metrics", {})
    leads = crm_state.get("leads", [])
    discovered_domains = crm_state.setdefault("discovered_domains", [])
    known_discovered_domains = {str(value).lower() for value in discovered_domains}
    newly_discovered_domains = []
    for item in leads_discovered:
        discovered_domain = str(item.get("domain", "")).strip().lower()
        if discovered_domain and discovered_domain not in known_discovered_domains:
            known_discovered_domains.add(discovered_domain)
            discovered_domains.append(discovered_domain)
            newly_discovered_domains.append(discovered_domain)

    metrics["total_leads_analyzed"] = len(discovered_domains)
    metrics["proposals_sent"] = sum(1 for lead in leads if lead.get("pitched_at"))
    metrics["qualified_replies"] = sum(1 for lead in leads if lead.get("status") == "REPLIED")
    metrics["deals_locked"] = sum(1 for lead in leads if lead.get("status") in ("DEAL_ACCEPTED_AWAITING_PAYMENT", "CLOSED_WON"))
    metrics["payment_action_required"] = sum(1 for lead in leads if lead.get("status") in ("DEAL_ACCEPTED_AWAITING_PAYMENT", "PAYMENT_QUERY_REQUIRES_HUMAN"))
    metrics["active_pipeline_value"] = sum(float(lead.get("quoted_amount", 0) or 0) for lead in leads if lead.get("status") in ("DEAL_ACCEPTED_AWAITING_PAYMENT", "CLOSED_WON"))
    metrics["leads_discovered_this_cycle"] = len(newly_discovered_domains)
    metrics["discovered_count"] = discovered_count
    metrics["mx_valid_count"] = mx_valid_count
    metrics["pending_prospects_for_review"] = len(prospect_pool)
    metrics["pending_compliance_review"] = sum(1 for item in prospect_pool if isinstance(item, dict) and item.get("status") == "PENDING_COMPLIANCE_REVIEW")
    metrics["ready_for_dispatch"] = sum(1 for item in prospect_pool if isinstance(item, dict) and item.get("status") == "READY_FOR_DISPATCH" and item.get("outreach_ready") is True)
    metrics["archived_unqualified_total"] = sum(1 for item in crm_state.get("archived_unqualified", []) if isinstance(item, dict) and item.get("status") == "ARCHIVED_UNQUALIFIED")
    metrics["archived_stale_total"] = sum(1 for item in crm_state.get("archived_stale", []) if isinstance(item, dict) and item.get("status") == "ARCHIVED_STALE")
    metrics["archived_unqualified_this_cycle"] = archive_stats["archived_this_cycle"]
    metrics["platform_opportunities_discovered_this_cycle"] = len(new_platform_opportunities)
    metrics["platform_opportunities_total"] = len(crm_state.get("platform_opportunities", []))
    metrics["serpapi_searches_this_month"] = reported_serpapi_usage
    metrics["serpapi_monthly_search_cap"] = reported_serpapi_cap
    metrics["serpapi_app_search_cap"] = monthly_cap
    metrics["email_ramp_daily_limit"] = daily_limit
    metrics["email_ramp_stage"] = ramp_status["stage"]
    metrics["email_ramp_quality_ok"] = ramp_status["quality_ok"]
    metrics["cold_emails_sent_this_cycle"] = pitched_this_cycle
    metrics["prospects_reviewed_this_cycle"] = prospects_reviewed_this_cycle
    metrics["compliance_skips_this_cycle"] = compliance_skips_this_cycle
    metrics["compliance_skip_reasons"] = compliance_skip_reasons
    metrics["reply_emails_sent_this_cycle"] = inbound_stats["auto_replies_sent"]
    metrics["emails_sent_this_cycle"] = pitched_this_cycle + inbound_stats["auto_replies_sent"]
    metrics["emails_attempted_total"] = len(outreach_attempts)
    metrics["total_reply_emails_sent"] = int(metrics.get("total_reply_emails_sent", 0) or 0) + inbound_stats["auto_replies_sent"]
    metrics["total_mails_sent"] = sum(1 for item in outreach_attempts if isinstance(item, dict) and item.get("status") == "SENT") + metrics["total_reply_emails_sent"]
    metrics["inbound_replies_this_cycle"] = inbound_stats["replies_processed"]
    metrics["qualified_replies_this_cycle"] = inbound_stats["qualified_replies"]
    metrics["bounces_this_cycle"] = inbound_stats["bounces_processed"]
    metrics["ghost_bounces_reset_this_cycle"] = ghost_bounces_reset
    probation_state = record_probation_run(
        probation_state,
        os.getenv("GITHUB_RUN_ID", cycle_started_at),
        bounce_count=inbound_stats.get("bounces_processed", 0),
    )
    crm_state["email_probation"] = probation_state
    metrics["email_probation_phase"] = int(probation_state.get("phase", 1))
    metrics["email_probation_clean_runs"] = int(probation_state.get("consecutive_clean_runs", 0))

    recovery.complete_if_started("Strategist", "cycle completed; no eligible lead required draft generation")
    guard.save_crm_state(crm_state)
    public_metrics = guard.export_public_metrics(crm_state)
    sent_this_cycle = []
    for lead in leads:
        try:
            current_status = None
            email = None
            domain = None
            mx_status = None
            recipient = None
            lead_id = None
            if not isinstance(lead, dict):
                continue
            current_status = str(lead.get("status", "")).upper()
            email = str(lead.get("email", "")).strip().lower()
            domain = str(lead.get("domain", "")).strip().lower()
            lead_id = str(lead.get("id", "")).strip()
            if not lead.get("pitched_at") or str(lead.get("pitched_at", "")) < cycle_started_at:
                continue
            sent_attempt = next((
                item for item in outreach_attempts
                if isinstance(item, dict)
                and item.get("status") == "SENT"
                and str(item.get("email", "")).strip().lower() == email
                and str(item.get("sent_at", "")) >= cycle_started_at
            ), {})
            sent_this_cycle.append({
                "business_name": lead.get("business_name", ""),
                "domain": domain,
                "email": email,
                "message_id": str(sent_attempt.get("message_id", "") or ""),
            })
        except Exception as exc:
            _notify_engine_error_shield(exc, f"cycle telemetry lead {lead_id or domain or 'unknown'}")
            continue
    cycle_details = {
        "recent_outreach": sent_this_cycle,
        "hunted_total": len(discovered_domains),
        "discovered_count": discovered_count,
        "mx_valid_count": mx_valid_count,
        "platform_opportunities": new_platform_opportunities[:5],
        "serpapi_searches_this_month": reported_serpapi_usage,
        "serpapi_monthly_search_cap": reported_serpapi_cap,
        "serpapi_app_search_cap": monthly_cap,
        "attempts_last_24h": rolling_attempts_in_last_24h(outreach_attempts),
        "daily_attempt_limit": daily_limit,
        "first_contact_cycle_limit": max(0, cycle_cap),
        "email_ramp_stage": ramp_status["stage"],
        "email_ramp_quality_ok": ramp_status["quality_ok"],
        "email_ramp_sent_30d": ramp_status["sent_30d"],
        "email_ramp_bounce_rate": ramp_status["bounce_rate"],
        "email_ramp_opt_out_rate": ramp_status["opt_out_rate"],
        "prospects_reviewed_this_cycle": prospects_reviewed_this_cycle,
        "pending_compliance_review": metrics["pending_compliance_review"],
        "pending_prospects_for_review": metrics["pending_prospects_for_review"],
        "ready_for_dispatch": metrics["ready_for_dispatch"],
        "archived_unqualified_total": metrics["archived_unqualified_total"],
        "archived_unqualified_this_cycle": metrics["archived_unqualified_this_cycle"],
        "compliance_restored_this_cycle": compliance_restored,
        "compliance_skips_this_cycle": compliance_skips_this_cycle,
        "compliance_skip_reasons": compliance_skip_reasons,
        "agent_health": recovery.snapshot(),
        "supervisor_actions": summarize_repairs(
            [recovery.summary()] + supervisor_events,
            archive_stats["archived_this_cycle"], metrics["ready_for_dispatch"]
        ),
        "run_url": (
            f"{os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/"
            f"{os.getenv('GITHUB_REPOSITORY', 'ummehiba290-dev/portfolio')}/actions/runs/{os.getenv('GITHUB_RUN_ID', '')}"
            if os.getenv("GITHUB_RUN_ID") else ""
        )
    }
    recovery.observe("Supervisor", "HEALTHY", "run completed; CRM state persisted and telemetry prepared")
    cycle_details["agent_health"] = recovery.snapshot()
    cycle_details["supervisor_actions"] = summarize_repairs(
        [recovery.summary()] + supervisor_events,
        archive_stats["archived_this_cycle"], metrics["ready_for_dispatch"]
    )
    # A degraded agent may still allow a safe cycle to finish. Escalate it
    # explicitly instead of reporting only a green workflow status.
    degraded_snapshot = recovery.snapshot()
    if any(
        isinstance(value, dict) and str(value.get("state", "")).upper() in {"DEGRADED", "FAILED", "BLOCKED"}
        for value in degraded_snapshot.values()
    ):
        from guardian import notify_red_alert
        alert_degraded_agents(degraded_snapshot, notify_red_alert, supervisor_events)
        cycle_details["supervisor_actions"] = summarize_repairs(
            [recovery.summary()] + supervisor_events,
            archive_stats["archived_this_cycle"], metrics["ready_for_dispatch"]
        )
    try:
        telemetry_delivered = send_cycle_telemetry(public_metrics, cycle_details)
    except Exception as exc:
        telemetry_delivered = False
        _notify_isolated_error("Boardroom telemetry", exc, retained_pending, retained_pending, supervisor_events)
    if not telemetry_delivered:
        supervisor_events.append("Cycle telemetry delivery failed; configured Discord channels require operator verification.")
        print("[BOARDROOM WARNING] Cycle report not delivered; Guardian failure alert remains the workflow-level fallback.")
    print(f"[*] Cycle complete | discovered: {len(leads_discovered)} | real sends: {pitched_this_cycle}")
    return public_metrics



def run_agency_cycle() -> Dict[str, Any]:
    """Master exception boundary: keep an isolated engine failure from killing the workflow process."""
    try:
        return _run_agency_cycle_impl()
    except Exception as exc:
        _notify_engine_error_shield(exc)
        # No automatic outreach retry is attempted after an unknown failure.
        return {
            "status": "DEGRADED",
            "engine_error": type(exc).__name__,
            "error_message": str(exc)[:500],
            "recovered": True,
        }




class AIOS:
    @staticmethod
    def run():
        return run_agency_cycle()


AgencyAIOS = AIOS


if __name__ == "__main__":
    run_agency_cycle()
