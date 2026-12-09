"Fail-closed country and sender-identity checks for commercial outreach."
import os


def normalise_country(value: str) -> str:
    normalised = " ".join(str(value or "").strip().casefold().replace("_", " ").split())
    aliases = {
        "us": "united states", "usa": "united states", "u.s.": "united states",
        "ca": "canada",
        "uk": "united kingdom", "gb": "united kingdom", "great britain": "united kingdom",
        "au": "australia", "nz": "new zealand", "pk": "pakistan",
    }
    return aliases.get(normalised, normalised)


def policy_supported_country_names() -> set[str]:
    """Countries with an explicit conservative policy implemented in this engine."""
    return {"united states", "canada", "united kingdom", "pakistan"}


def _has_consent_evidence(lead: dict) -> bool:
    """Require a recorded source/date/method, not a free-form assertion."""
    evidence = lead.get("consent_evidence")
    return (
        isinstance(evidence, dict)
        and bool(str(evidence.get("source", "")).strip())
        and bool(str(evidence.get("method", "")).strip())
        and bool(str(evidence.get("recorded_at", "")).strip())
    )


def check_outreach_compliance(lead: dict) -> tuple[bool, str]:
    """Only permit explicitly approved countries with a conservative implemented rule."""
    country = normalise_country(lead.get("country", ""))
    approved = {
        normalise_country(item)
        for item in os.getenv("OUTREACH_APPROVED_COUNTRIES", "").replace(";", ",").split(",")
        if item.strip()
    }
    if not country:
        return False, "business country could not be verified from its public website"
    if country not in approved:
        return False, "recipient country is not on the operator-approved compliance allowlist"
    if country not in policy_supported_country_names():
        return False, "no reviewed country-specific outreach policy is implemented; market is held"

    postal_address = os.getenv("BUSINESS_POSTAL_ADDRESS", "").strip()
    if not postal_address:
        return False, "a business postal address is not configured"
    if os.getenv("BUSINESS_POSTAL_ADDRESS_VERIFIED", "").strip().lower() != "true":
        return False, "business postal address has not been explicitly verified for legal use"

    if country in {"canada", "pakistan"} and not _has_consent_evidence(lead):
        return False, f"{country.title()} outreach requires recorded consent evidence before any marketing email"

    if country == "united kingdom":
        if str(lead.get("subscriber_type", "")).casefold() != "corporate":
            return False, "UK recipient is not verified as a corporate subscriber"
        if not lead.get("legitimate_interest_assessed"):
            return False, "UK GDPR legitimate-interests assessment is not recorded"

    return True, "market is allowlisted and required country-specific checks are present"
