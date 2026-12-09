"""No-send production readiness checks. This script never dispatches email."""
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from ai_gateway import generate_text
from commander import EmailCommander
from crypto_guard import CryptoGuard
from scraper import get_serpapi_account_info
from compliance import normalise_country, policy_supported_country_names


failures = []


def report(label: str, ok: bool, detail: str):
    print(f"[PREFLIGHT {'PASS' if ok else 'BLOCK'}] {label}: {detail}")
    if not ok:
        failures.append(label)


def parse_approved_countries(value: str) -> list[str]:
    """Return a normalized, deduplicated country list; never treat '*' as approval."""
    items = []
    for item in str(value or "").replace(";", ",").split(","):
        country = " ".join(item.strip().casefold().split())
        if country and country not in items:
            items.append(country)
    if any(item in {"*", "world", "worldwide", "all"} for item in items):
        return []
    return items


def verify_discord_webhook(url: str) -> bool:
    """Verify webhook credentials with a read-only GET; never posts a test message."""
    value = str(url or "").strip()
    try:
        parsed = urllib.parse.urlsplit(value)
        if parsed.scheme != "https" or parsed.hostname not in {"discord.com", "discordapp.com"}:
            return False
        if not parsed.path.startswith("/api/webhooks/") or parsed.query or parsed.fragment:
            return False
        request = urllib.request.Request(value, headers={"User-Agent": "Ummehiba-Preflight/1.0"}, method="GET")
        with urllib.request.urlopen(request, timeout=8) as response:
            return response.status == 200
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError):
        return False


def sender_postal_address_status(postal_address: str, address_verified: bool) -> tuple[bool, str]:
    """Explain which sender-address prerequisite is missing without exposing its value."""
    if not str(postal_address or "").strip():
        return False, "BUSINESS_POSTAL_ADDRESS secret is missing; live sending blocked"
    if not address_verified:
        return False, "address secret is configured, but BUSINESS_POSTAL_ADDRESS_VERIFIED repository variable is not true; live sending blocked"
    return True, "configured and operator-attested as a valid business mailing address"


def main() -> int:
    failures.clear()

    key = os.getenv("CRM_ENCRYPTION_KEY", "").strip()
    try:
        state = CryptoGuard(key=key).load_crm_state()
        report("Encrypted CRM", isinstance(state, dict), "encryption key validated and CRM state readable")
    except Exception as exc:
        report("Encrypted CRM", False, f"CRM validation failed ({type(exc).__name__})")

    commander = EmailCommander(audit_mode=False)
    gmail_ok = commander.verify_connectivity()
    report("Gmail SMTP/IMAP", gmail_ok, "authentication checked without sending email" if gmail_ok else "credentials or Gmail authentication failed")

    serpapi_key = os.getenv("SERPAPI_API_KEY", "").strip()
    account_info = get_serpapi_account_info() if serpapi_key else {}
    if account_info:
        plan_limit = int(account_info.get("searches_per_month", 0) or 0)
        plan_used = int(account_info.get("this_month_usage", 0) or 0)
        plan_remaining = account_info.get("plan_searches_left")
        if plan_remaining is None:
            plan_remaining = account_info.get("total_searches_left", 0)
        try:
            app_cap = int(os.getenv("SERPAPI_MONTHLY_SEARCH_CAP", "240").strip() or "240")
        except (TypeError, ValueError):
            app_cap = 240
        available_plan_limit = plan_limit or int(plan_remaining or 0)
        budget_ok = bool(available_plan_limit) and int(plan_remaining or 0) > 0 and 0 < app_cap <= available_plan_limit
        report(
            "Search provider",
            budget_ok,
            f"account authenticated; {plan_used}/{plan_limit} searches used, {int(plan_remaining or 0)} remaining; app cap {app_cap}",
        )
    else:
        detail = "SerpApi account authentication or plan information unavailable" if serpapi_key else "SERPAPI_API_KEY secret is missing"
        report("Search provider", False, detail)

    ai_response = generate_text("Return exactly UMMEHIBA_PREFLIGHT_OK and nothing else.", timeout=20)
    ai_ok = bool(ai_response and "UMMEHIBA_PREFLIGHT_OK" in ai_response)
    report("Gemini AI", ai_ok, "model returned the test response" if ai_ok else "no valid model response; live AI-personalised outreach must remain blocked")

    postal_address = os.getenv("BUSINESS_POSTAL_ADDRESS", "").strip()
    address_verified = os.getenv("BUSINESS_POSTAL_ADDRESS_VERIFIED", "").strip().lower() == "true"
    address_ok, address_detail = sender_postal_address_status(postal_address, address_verified)
    report("Sender postal address", address_ok, address_detail)

    approved_countries = parse_approved_countries(os.getenv("OUTREACH_APPROVED_COUNTRIES", ""))
    supported_countries = policy_supported_country_names()
    normalised_countries = {normalise_country(item) for item in approved_countries}
    supported_entries = sorted(normalised_countries & supported_countries)
    unsupported_entries = sorted(normalised_countries - supported_countries)
    country_detail = (
        f"configured={', '.join(sorted(approved_countries))}; "
        f"implemented_policy={', '.join(supported_entries) or 'none'}; "
        f"held_without_policy={', '.join(unsupported_entries) or 'none'}"
    )
    report(
        "Country compliance allowlist",
        bool(approved_countries) and bool(supported_entries),
        country_detail if approved_countries else "OUTREACH_APPROVED_COUNTRIES variable is missing, empty, or uses a prohibited wildcard",
    )

    webhook_names = ("DISCORD_BOSS_WEBHOOK", "DEAL_LOCK_WEBHOOK", "BOSS_DISCORD", "BOSS_DISCORD_WEBHOOK")
    webhook_urls = list(dict.fromkeys(os.getenv(name, "").strip() for name in webhook_names if os.getenv(name, "").strip()))
    discord_ok = any(verify_discord_webhook(url) for url in webhook_urls)
    report("Discord alerts", discord_ok, "a configured webhook authenticated via read-only GET" if discord_ok else "no configured Discord webhook could be authenticated")

    enabled = os.getenv("ENABLE_AUTONOMOUS_OUTREACH", "").strip().lower() == "true"
    allow_enabled = os.getenv("PREFLIGHT_ALLOW_ENABLED", "").strip().lower() == "true"
    switch_ok = not enabled or allow_enabled
    report(
        "Live-send safety switch",
        switch_ok,
        "enabled only for the workflow's immediately preceding production gate" if enabled and allow_enabled
        else "still disabled; this preflight has no email-send code path" if not enabled
        else "unexpectedly enabled; run the no-send preflight with the switch disabled first",
    )

    print(f"[PREFLIGHT RESULT] {'READY FOR PRODUCTION GATE' if not failures else 'BLOCKED'} | failed checks: {len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
