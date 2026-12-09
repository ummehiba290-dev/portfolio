"""Fail-closed country and sender-identity checks for commercial outreach."""
import os


def _normalise_country(value: str) -> str:
    normalised = " ".join(str(value or "").strip().casefold().replace("_", " ").split())
    aliases = {
        "us": "united states", "usa": "united states", "u.s.": "united states",
        "ca": "canada",
        "uk": "united kingdom", "gb": "united kingdom", "great britain": "united kingdom",
        "au": "australia", "nz": "new zealand",
    }
    return aliases.get(normalised, normalised)


def check_outreach_compliance(lead: dict) -> tuple[bool, str]:
    """Only permit markets explicitly approved by the operator after legal review."""
    country = _normalise_country(lead.get("country", ""))
    approved = {
        _normalise_country(item)
        for item in os.getenv("OUTREACH_APPROVED_COUNTRIES", "").replace(";", ",").split(",")
        if item.strip()
    }
    if not country:
        return False, "business country could not be verified from its public website"
    if country not in approved:
        return False, "recipient country is not on the operator-approved compliance allowlist"

    postal_address = os.getenv("BUSINESS_POSTAL_ADDRESS", "").strip()
    if not postal_address:
        return False, "a valid business postal address is not configured"

    if country in {"canada", "ca"} and not lead.get("consent_evidence"):
        return False, "Canada outreach requires recorded express or valid implied consent evidence"

    if country in {"united kingdom", "uk", "gb", "great britain"}:
        if str(lead.get("subscriber_type", "")).casefold() != "corporate":
            return False, "UK recipient is not verified as a corporate subscriber"
        if not lead.get("legitimate_interest_assessed"):
            return False, "UK GDPR legitimate-interests assessment is not recorded"

    return True, "market is allowlisted and required sender details are present"
