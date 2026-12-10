"""Fail-closed country and sender-identity checks for commercial outreach."""
import os


def normalise_country(value: str) -> str:
    normalised = " ".join(str(value or "").strip().casefold().replace("_", " ").split())
    aliases = {
        "us": "united states", "usa": "united states", "u.s.": "united states",
        "ca": "canada",
        "uk": "united kingdom", "gb": "united kingdom", "great britain": "united kingdom",
        "au": "australia", "nz": "new zealand", "pk": "pakistan",
        "ae": "united arab emirates", "uae": "united arab emirates",
        "de": "germany", "fr": "france", "sg": "singapore",
        "sa": "saudi arabia", "ksa": "saudi arabia",
    }
    return aliases.get(normalised, normalised)


def policy_supported_country_names() -> set[str]:
    """Countries with an explicit conservative policy implemented in this engine."""
    return {
        "united states", "canada", "united kingdom", "pakistan",
        "australia", "united arab emirates", "germany", "france",
        "singapore", "saudi arabia", "new zealand",
    }


def _verified_osm_country(lead: dict) -> str:
    """Read ISO country data only when its OSM/Nominatim provenance is explicit."""
    evidence = lead.get("country_evidence")
    evidence = evidence if isinstance(evidence, dict) else {}
    source = str(
        lead.get("country_source")
        or evidence.get("source")
        or evidence.get("provider")
        or ""
    ).casefold()
    verified = lead.get("country_verified") is True or evidence.get("verified") is True
    code = (
        lead.get("country_code")
        or evidence.get("country_code")
        or evidence.get("country")
        or ""
    )
    # A full country name extracted from explicit public structured business
    # address data remains compatible with legacy records. ISO codes require
    # the stronger, auditable OSM/Nominatim provenance check.
    if not code and lead.get("country"):
        value = str(lead.get("country")).strip()
        if len(value) != 2:
            return normalise_country(value)
        code = value
    if not verified or not any(token in source for token in ("openstreetmap", "nominatim", "osm")):
        return ""
    return normalise_country(code)


def _has_approved_lia(lead: dict) -> bool:
    """Require a completed, reviewable LIA; a boolean alone is not an assessment."""
    lia = lead.get("legitimate_interests_assessment")
    if not isinstance(lia, dict):
        return False
    required = ("purpose", "necessity", "balancing_test", "reviewed_by", "reviewed_at")
    return (
        str(lia.get("status", "")).casefold() == "approved"
        and all(str(lia.get(key, "")).strip() for key in required)
    )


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
    """Only permit explicitly approved countries with conservative country-specific gates."""
    # OSM country_code is authoritative only with explicit verified provenance.
    # Never infer verification from a ccTLD, email domain, or bare ISO code.
    country = _verified_osm_country(lead)
    if not country:
        return False, "business country lacks verified OpenStreetMap/Nominatim evidence"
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

    consent_required = {
        "canada", "pakistan", "australia", "united arab emirates",
        "germany", "singapore", "saudi arabia", "new zealand",
    }
    if country in consent_required and not _has_consent_evidence(lead):
        return False, f"{country.title()} outreach requires recorded consent evidence before any marketing email"

    if country == "united kingdom":
        if str(lead.get("subscriber_type", "")).casefold() != "corporate":
            return False, "UK recipient is not verified as a corporate subscriber"
        if not _has_approved_lia(lead):
            return False, "UK legitimate-interests assessment requires a completed, documented human-reviewed LIA"

    if country == "france":
        if str(lead.get("subscriber_type", "")).casefold() not in {"corporate", "professional"}:
            return False, "France B2B outreach requires a verified professional recipient"
        if not lead.get("professional_role_relevance"):
            return False, "France B2B offer is not recorded as relevant to the recipient's professional role"
        if not lead.get("prior_information_provided"):
            return False, "France recipient has not been recorded as informed about the use of their contact details"
        if not lead.get("no_objection_recorded"):
            return False, "France recipient objection status is not recorded as clear"

    return True, "market is allowlisted and required country-specific checks are present"
