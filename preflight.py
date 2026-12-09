"""No-send production readiness checks. This script never dispatches email."""
import os
import sys

from ai_gateway import generate_text
from commander import EmailCommander
from crypto_guard import CryptoGuard
from scraper import get_serpapi_account_info


failures = []


def report(label: str, ok: bool, detail: str):
    print(f"[PREFLIGHT {'PASS' if ok else 'BLOCK'}] {label}: {detail}")
    if not ok:
        failures.append(label)


def main() -> int:
    key = os.getenv("CRM_ENCRYPTION_KEY", "").strip()
    try:
        state = CryptoGuard(key=key).load_crm_state()
        report("Encrypted CRM", isinstance(state, dict), "encryption key validated and CRM state readable")
    except Exception as exc:
        report("Encrypted CRM", False, f"CRM validation failed ({type(exc).__name__})")

    commander = EmailCommander(audit_mode=False)
    report("Gmail SMTP/IMAP", commander.verify_connectivity(), "authentication checked without sending email")

    account_info = get_serpapi_account_info()
    if account_info:
        plan_limit = int(account_info.get("searches_per_month", 0) or 0)
        plan_used = int(account_info.get("this_month_usage", 0) or 0)
        plan_remaining = account_info.get("plan_searches_left") or account_info.get("total_searches_left") or 0
        try:
            app_cap = int(os.getenv("SERPAPI_MONTHLY_SEARCH_CAP", "240").strip() or "240")
        except (TypeError, ValueError):
            app_cap = 240
        available_plan_limit = plan_limit or int(plan_remaining)
        budget_ok = bool(available_plan_limit) and int(plan_remaining) > 0 and 0 < app_cap <= available_plan_limit
        report(
            "Search provider",
            budget_ok,
            f"{account_info.get('plan_name', 'SerpApi')} authenticated; {plan_used}/{plan_limit} searches used, {int(plan_remaining)} remaining; app cap {app_cap} (account check uses no search credits)",
        )
    else:
        report("Search provider", False, "SerpApi account authentication or plan information unavailable")

    ai_response = generate_text("Return exactly UMMEHIBA_PREFLIGHT_OK and nothing else.", timeout=20)
    ai_ok = bool(ai_response and "UMMEHIBA_PREFLIGHT_OK" in ai_response)
    report("Gemini AI", ai_ok, "model returned the test response" if ai_ok else "no valid model response; live AI-personalised outreach must remain blocked")

    postal_address = os.getenv("BUSINESS_POSTAL_ADDRESS", "").strip()
    approved_countries = os.getenv("OUTREACH_APPROVED_COUNTRIES", "").strip()
    report("Sender postal address", bool(postal_address), "configured" if postal_address else "BUSINESS_POSTAL_ADDRESS secret is missing")
    report("Country compliance allowlist", bool(approved_countries), "configured; each country still requires legal review" if approved_countries else "OUTREACH_APPROVED_COUNTRIES variable is missing")

    discord_ready = any(os.getenv(name, "").strip() for name in (
        "DISCORD_BOSS_WEBHOOK", "DEAL_LOCK_WEBHOOK", "BOSS_DISCORD"
    ))
    report("Discord alerts", discord_ready, "at least one webhook configured; last cycle report delivery was separately tested" if discord_ready else "no Discord webhook configured")

    if os.getenv("ENABLE_AUTONOMOUS_OUTREACH", "").strip().lower() == "true":
        report("Live-send safety switch", False, "switch is already true; keep it false until every preflight item and legal review is complete")
    else:
        report("Live-send safety switch", True, "still disabled; this preflight has no email-send code path")

    print(f"[PREFLIGHT RESULT] {'BLOCKED' if failures else 'READY FOR HUMAN REVIEW'} | failed checks: {len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
