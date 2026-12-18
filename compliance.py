"""Fail-closed country and sender-identity checks for commercial outreach."""
import os
import re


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
    osm = lead.get("osm_metadata") if isinstance(lead.get("osm_metadata"), dict) else {}
    source = str(
        lead.get("source")
        or lead.get("discovery_source")
        or lead.get("country_source")
        or evidence.get("source")
        or evidence.get("provider")
        or osm.get("provider")
        or ""
    ).casefold()
    osm_verified = (
        lead.get("osm_metadata_verified") is True
        and osm.get("verified") is True
        and str(osm.get("provider", "")).casefold() in {"openstreetmap_nominatim", "osm_nominatim", "openstreetmap_overpass"}
        and bool(str(osm.get("business_name", "")).strip())
        and bool(str(osm.get("city", "")).strip())
        and bool(str(osm.get("domain", "")).strip())
        and str(osm.get("domain", "")).strip().lower() == str(lead.get("domain", "")).strip().lower()
        and re.sub(r"^www\.", "", re.sub(r"^https?://", "", str(osm.get("website", "")).strip().lower()).split("/", 1)[0]) == re.sub(r"^www\.", "", str(osm.get("domain", "")).strip().lower())
    )
    # A record explicitly claiming OSM provenance must pass the full OSM/domain binding check;
    # legacy country flags must not rescue malformed or cross-domain OSM metadata.
    if "osm_nominatim" in source and not osm_verified:
        return ""
    verified = lead.get("country_verified") is True or evidence.get("verified") is True or osm_verified
    code = (
        lead.get("country_code")
        or osm.get("country_code")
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
    accepted_sources = ("openstreetmap", "nominatim", "osm", "schema_org_public_business_address", "verified_public_footer_address_phone", "verified_us_state_zip_phone")
    if not verified or not any(token in source for token in accepted_sources):
        return ""
    return normalise_country(code)


def _uk_lia_policy_is_operator_approved() -> bool:
    """Require explicit operator sign-off before applying the campaign LIA template."""
    return (
        os.getenv("UK_B2B_LIA_POLICY_APPROVED", "").strip().lower() == "true"
        and bool(os.getenv("UK_B2B_LIA_REVIEWER", "").strip())
        and bool(os.getenv("UK_B2B_LIA_REVIEWED_AT", "").strip())
    )


def record_preapproved_uk_b2b_lia(lead: dict, checked_at: str = "") -> bool:
    """Attach the signed campaign LIA only to verified, role-relevant corporate leads."""
    if not isinstance(lead, dict) or not _uk_lia_policy_is_operator_approved():
        return False
    if _verified_osm_country(lead) != "united kingdom":
        return False
    if str(lead.get("subscriber_type", "")).casefold() != "corporate":
        return False
    if not (lead.get("professional_role_relevance") is True or lead.get("contact_role_relevance") is True):
        return False
    reviewed_at = os.getenv("UK_B2B_LIA_REVIEWED_AT", "").strip()
    lead["legitimate_interests_assessment"] = {
        "status": "approved",
        "policy_id": "ummehiba-uk-corporate-b2b-lia-v1",
        "purpose": "Technical speed and security audit outreach to verified UK corporate businesses.",
        "necessity": "Targeted, role-relevant B2B contact about a technical audit; scope limited to the relevant business contact and one-to-one outreach.",
        "balancing_test": "Minimal privacy impact is asserted only for public, role-relevant corporate contact details; safeguards include truthful sender identity, low-volume targeted contact, clear privacy information, immediate opt-out handling, suppression, and no repeated contact after objection.",
        "reviewed_by": os.getenv("UK_B2B_LIA_REVIEWER", "").strip(),
        "reviewed_at": reviewed_at,
        "recorded_at": checked_at or reviewed_at,
        "assessment_scope": "campaign_template_plus_lead_relevance_check",
        "safeguards": [
            "public business contact details only",
            "role-relevant corporate outreach",
            "single targeted first-contact email",
            "clear STOP opt-out and immediate suppression",
            "verified sender identity and postal address",
            "no follow-up after objection or opt-out",
        ],
    }
    return True



def _has_verified_public_business_contact(lead: dict) -> bool:
    """Require a syntactically valid public business email and verified MX evidence."""
    email = str(lead.get("email", "")).strip()
    if len(email) > 254 or email.count("@") != 1 or any(ch.isspace() for ch in email):
        return False
    local, domain = email.rsplit("@", 1)
    if not local or "." not in domain or domain.startswith(".") or domain.endswith("."):
        return False
    return lead.get("email_mx_verified") is True and lead.get("public_email_evidence") is True




US_STATE_NAMES = {
"alabama":"AL","alaska":"AK","arizona":"AZ","arkansas":"AR","california":"CA","colorado":"CO",
"connecticut":"CT","delaware":"DE","florida":"FL","georgia":"GA","hawaii":"HI","idaho":"ID",
"illinois":"IL","indiana":"IN","iowa":"IA","kansas":"KS","kentucky":"KY","louisiana":"LA",
"maine":"ME","maryland":"MD","massachusetts":"MA","michigan":"MI","minnesota":"MN",
"mississippi":"MS","missouri":"MO","montana":"MT","nebraska":"NE","nevada":"NV",
"new hampshire":"NH","new jersey":"NJ","new mexico":"NM","new york":"NY",
"north carolina":"NC","north dakota":"ND","ohio":"OH","oklahoma":"OK","oregon":"OR",
"pennsylvania":"PA","rhode island":"RI","south carolina":"SC","south dakota":"SD",
"tennessee":"TN","texas":"TX","utah":"UT","vermont":"VT","virginia":"VA",
"washington":"WA","west virginia":"WV","wisconsin":"WI","wyoming":"WY",
"district of columbia":"DC",
}

def _normalise_us_state_zip(address: str) -> bool:
    value = " ".join(str(address or "").replace(",", " ").split())
    codes = "|".join(US_STATE_NAMES.values())
    if re.search(r"\b(?:" + codes + r")\s+\d{5}(?:-\d{4})?\b", value, re.I):
        return True
    names = "|".join(re.escape(name) for name in sorted(US_STATE_NAMES, key=len, reverse=True))
    return bool(re.search(r"\b(?:" + names + r")\s+\d{5}(?:-\d{4})?\b", value, re.I))

def _normalise_us_phone(phone: str, public_address: str = "") -> bool:
    """Accept +1 or local 10-digit NANP format only when paired with US state+ZIP."""
    value = str(phone or "").strip()
    digits = re.sub(r"\D", "", value)
    if value.startswith("+1") and len(digits) == 11:
        national = digits[1:]
    elif len(digits) == 11 and digits.startswith("1"):
        national = digits[1:]
    elif len(digits) == 10 and _normalise_us_state_zip(public_address):
        national = digits
    else:
        national = ""
    return bool(len(national) == 10 and national[0] in "23456789" and national[3] in "23456789")

def _normalise_us_business_fields(lead: dict) -> tuple[str, str]:
    name = " ".join(str(lead.get(k) or "").strip() for k in
                     ("business_name", "source_title", "legal_name", "domain")
                     if str(lead.get(k) or "").strip())
    category = " ".join(str(lead.get(k) or "").strip() for k in
                         ("business_category", "subscriber_type", "category")
                         if str(lead.get(k) or "").strip())
    return name.casefold(), category.casefold()

def _is_verified_osm_b2b_entity(lead: dict) -> bool:
    """Require a coherent OSM business-place record bound to its public email domain."""
    if not isinstance(lead, dict):
        return False
    meta = lead.get("osm_metadata") if isinstance(lead.get("osm_metadata"), dict) else {}
    domain = str(lead.get("domain", "")).strip().lower().removeprefix("www.")
    email = str(lead.get("email", "")).strip().lower()
    if email.count("@") != 1:
        return False
    email_domain = email.rsplit("@", 1)[1].rstrip(".")
    website = str(lead.get("website") or meta.get("website") or "").strip().lower()
    website_host = re.sub(r"^https?://", "", website).split("/", 1)[0].split(":", 1)[0].removeprefix("www.")
    return bool(
        lead.get("source") == "osm_nominatim_verified"
        and lead.get("osm_metadata_verified") is True
        and meta.get("verified") is True
        and str(meta.get("provider", "")).casefold() in {"openstreetmap_nominatim", "osm_nominatim", "openstreetmap_overpass"}
        and str(meta.get("business_name", "")).strip()
        and str(meta.get("city", "")).strip()
        and str(meta.get("country_code") or lead.get("country_code") or "").strip().upper() in {"US", "GB", "CA", "AU", "AE"}
        and domain and email_domain == domain and website_host == domain
        and lead.get("email_mx_verified") is True
        and lead.get("public_email_evidence") is True
    )


def validate_us_b2b_identity(lead: dict) -> tuple[bool, str]:
    """Validate US commercial identity; phone is supplementary when OSM proves the place."""
    if not isinstance(lead, dict):
        return False, "candidate is not a business record"
    if not _is_us_corporate_business(lead):
        return False, "US_B2B_identity_needs_a_recognized_business/practice,_public_state+ZIPaddress,+1phone"
    return True, "US business identity is supported by public address/phone or verified OSM place evidence"


def validate_b2b_identity(lead: dict) -> tuple[bool, str]:
    """Route identity checks by verified country; never apply US-specific rules cross-market."""
    country = _verified_osm_country(lead)
    if not country:
        return False, "business country lacks verified OpenStreetMap/Nominatim evidence"
    if country == "united states":
        return validate_us_b2b_identity(lead)
    if country == "united kingdom":
        if str(lead.get("subscriber_type", "")).casefold() != "corporate":
            return False, "UK recipient is not verified as a corporate subscriber"
        if not (lead.get("professional_role_relevance") is True or lead.get("contact_role_relevance") is True):
            return False, "UK B2B contact lacks specific professional role-relevance evidence"
        return True, "UK corporate subscriber and role-relevant mailbox identity checks passed"
    if country in {"canada", "australia", "united arab emirates"}:
        if not _is_verified_osm_b2b_entity(lead):
            return False, f"{country.title()} business identity lacks matching public corporate email, verified MX and OSM place evidence"
        return True, f"{country.title()} business identity evidence passed; separate marketing permission gate still applies"
    return False, "no country-specific B2B identity policy is configured"


def _is_us_corporate_business(lead: dict) -> bool:
    """Internal B2B classification; not a legal CAN-SPAM subscriber category."""
    name, category = _normalise_us_business_fields(lead)
    schema = lead.get("schema_org_types") or lead.get("schema_org_type") or ""
    if isinstance(schema, (list, tuple, set)):
        schema = " ".join(str(item) for item in schema)
    schema = str(schema).casefold()
    legal_entity = re.search(r"\b(?:llc|l\.?l\.?c\.?|incorporated|inc\.?|corp(?:oration)?\.?|company|co\.?|limited|ltd\.?|pllc|pc)\b", name)
    practice = re.search(r"\b(?:dental|dentist|medical|physician|clinic|healthcare|contractors?|contracting|roofing|roofer|hvac|electric|electrician|electrical|plumbing|plumber|lawyer|law|law firm|attorney|professional practice)\b", name + " " + category)
    schema_business = any(token in schema for token in ("corporation", "organization", "localbusiness", "professionalservice", "medicalbusiness", "dentist", "lawfirm"))
    address = str(lead.get("public_business_address") or "")
    phone = str(lead.get("public_business_phone") or "")
    us_phone = _normalise_us_phone(phone, address)
    us_state_zip = _normalise_us_state_zip(address)
    osm_verified_entity = _is_verified_osm_b2b_entity(lead)
    osm_meta = lead.get("osm_metadata") if isinstance(lead.get("osm_metadata"), dict) else {}
    traditional_public_identity = us_state_zip and us_phone
    # A coherent verified OSM place already establishes a physical business
    # location (name + city + country + matching website/domain). Phone and
    # state/postcode tags are supplementary and may be absent from the map.
    return bool(
        (legal_entity or practice or schema_business)
        and (traditional_public_identity or osm_verified_entity)
        and bool(str(lead.get("public_business_address") or osm_meta.get("address") or "").strip())
        and lead.get("public_email_evidence") is True
        and lead.get("email_mx_verified") is True
    )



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

    # Apply the new country-routed identity classifier only to candidates
    # carrying the verified OSM provenance it was designed to validate.
    # Legacy/non-OSM candidates continue through their existing country handlers.
    if lead.get("source") == "osm_nominatim_verified":
        identity_ok, identity_reason = validate_b2b_identity(lead)
        if not identity_ok:
            return False, identity_reason

    postal_address = os.getenv("BUSINESS_POSTAL_ADDRESS", "").strip()
    if not postal_address:
        return False, "a business postal address is not configured"
    if os.getenv("BUSINESS_POSTAL_ADDRESS_VERIFIED", "").strip().lower() != "true":
        return False, "business postal address has not been explicitly verified for legal use"

    if country in {"united states", "united kingdom"} and not _has_verified_public_business_contact(lead):
        return False, "US/UK B2B outreach requires a valid public business email with verified MX and public-contact evidence"

    consent_required = {
        "canada", "pakistan", "australia", "united arab emirates",
        "germany", "singapore", "saudi arabia", "new zealand",
    }
    if country in consent_required and not _has_consent_evidence(lead):
        return False, f"{country.title()} outreach requires recorded consent evidence before any marketing email"

    if country == "united kingdom":
        if str(lead.get("subscriber_type", "")).casefold() != "corporate":
            return False, "UK recipient is not verified as a corporate subscriber"
        # A documented LIA does not turn a generic triage inbox into a
        # role-relevant contact. Require explicit evidence from the strict
        # mailbox/business-role classifier for every UK discovery candidate.
        if not (
            lead.get("professional_role_relevance") is True
            or lead.get("contact_role_relevance") is True
        ):
            return False, "UK B2B contact lacks specific professional role-relevance evidence"
        record_preapproved_uk_b2b_lia(lead)
        if not _has_approved_lia(lead):
            return False, "UK documented campaign LIA is not operator-approved or lead role-relevance evidence is missing"

    if country == "united states":
        # US CAN-SPAM has no separate corporate-subscriber test. Apply an
        # internal B2B classifier using public business identity/address/phone,
        # a published company-domain email and MX; MX is not mailbox proof.
        identity_ok, identity_reason = validate_us_b2b_identity(lead)
        if not identity_ok:
            return False, identity_reason
        if not postal_address or os.getenv("BUSINESS_POSTAL_ADDRESS_VERIFIED", "").strip().lower() != "true":
            return False, "US CAN-SPAM sender mailing address must be configured and explicitly verified"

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
