import os
import unittest
from unittest.mock import patch

from compliance import check_outreach_compliance, _is_us_corporate_business


ADDRESS_ENV = {
    "BUSINESS_POSTAL_ADDRESS": "Registered business mailbox, City, ZIP",
    "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true",
}


class TestOutreachCompliance(unittest.TestCase):
    @patch.dict(os.environ, {
        "OUTREACH_APPROVED_COUNTRIES": "GB",
        "BUSINESS_POSTAL_ADDRESS": "Verified Business Address",
        "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true",
    }, clear=False)
    def test_verified_osm_country_code_is_accepted(self):
        lead = {
            "country_code": "GB", "country_verified": True,
            "country_source": "openstreetmap_nominatim",
            "subscriber_type": "corporate",
            "professional_role_relevance": True,
            "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True,
            "legitimate_interests_assessment": {
                "status": "approved", "purpose": "Website performance audit outreach",
                "necessity": "Relevant corporate contact channel",
                "balancing_test": "Documented impact and safeguards reviewed",
                "reviewed_by": "Compliance reviewer",
                "reviewed_at": "2026-12-09T10:00:00Z",
            },
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {
        "OUTREACH_APPROVED_COUNTRIES": "GB",
        "BUSINESS_POSTAL_ADDRESS": "Verified Business Address",
        "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true",
    }, clear=False)
    def test_bare_country_code_without_osm_verification_is_rejected(self):
        ok, reason = check_outreach_compliance({"country_code": "GB"})
        self.assertFalse(ok)
        self.assertIn("country", reason.lower())


    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", **ADDRESS_ENV})
    def test_allows_approved_us_market_with_sender_address(self):
        ok, reason = check_outreach_compliance({"country": "United States", "subscriber_type": "corporate", "business_name": "Acme LLC", "public_business_address": "123 Main Street, Austin, TX 78701", "public_business_phone": "512 555 0100", "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True})
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "US", **ADDRESS_ENV})
    def test_us_commercial_categories_do_not_require_corporate_subscriber_type(self):
        cases = [
            ("Collier Wilson Law", "Law Firm"),
            ("Miami Smile Dental", "Dental Practice"),
            ("Austin Medical Clinic", "Medical"),
            ("AZ Sky Mechanical", "HVAC Contractor"),
            ("Dallas Roof Pros", "Roofing"),
            ("Houston Commercial Contractors", "Contractors"),
        ]
        for name, category in cases:
            with self.subTest(category=category):
                lead = {
                    "country": "US", "country_verified": True,
                    "country_source": "verified_us_state_zip_phone",
                    "business_name": name, "business_category": category,
                    "subscriber_type": "professional",
                    "public_business_address": "123 Main Street, Austin, TX 78701",
                    "public_business_phone": "+1 512 555 0100",
                    "email": "contact@example.com",
                    "email_mx_verified": True, "public_email_evidence": True,
                }
                allowed, reason = check_outreach_compliance(lead)
                self.assertTrue(allowed, f"{category}: {reason}")

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "US", **ADDRESS_ENV})
    def test_us_local_ten_digit_phone_requires_state_zip(self):
        lead = {
            "country": "US", "country_verified": True,
            "country_source": "verified_us_state_zip_phone",
            "business_name": "Miami Smile Dental", "business_category": "Dental Practice",
            "public_business_address": "123 Main Street, Miami, Florida",
            "public_business_phone": "305 555 0100",
            "email": "contact@example.com", "email_mx_verified": True,
            "public_email_evidence": True,
        }
        allowed, reason = check_outreach_compliance(lead)
        self.assertFalse(allowed)
        self.assertIn("state+ZIP", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", "BUSINESS_POSTAL_ADDRESS": ""})
    def test_blocks_without_postal_address(self):
        ok, _ = check_outreach_compliance({"country": "United States", "subscriber_type": "corporate", "business_name": "Acme LLC", "public_business_address": "123 Main Street, Austin, TX 78701", "public_business_phone": "+1 512 555 0100", "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True})
        self.assertFalse(ok)

    @patch.dict(os.environ, {
        "OUTREACH_APPROVED_COUNTRIES": "United States",
        "BUSINESS_POSTAL_ADDRESS": "Registered business mailbox, City, ZIP",
        "BUSINESS_POSTAL_ADDRESS_VERIFIED": "false",
    }, clear=False)
    def test_blocks_unverified_postal_address(self):
        ok, reason = check_outreach_compliance({"country": "United States", "subscriber_type": "corporate", "business_name": "Acme LLC", "public_business_address": "123 Main Street, Austin, TX 78701", "public_business_phone": "+1 512 555 0100", "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True})
        self.assertFalse(ok)
        self.assertIn("not been explicitly verified", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "US", **ADDRESS_ENV})
    def test_normalises_country_codes(self):
        ok, reason = check_outreach_compliance({"country": "United States", "subscriber_type": "corporate", "business_name": "Acme LLC", "public_business_address": "123 Main Street, Austin, TX 78701", "public_business_phone": "+1 512 555 0100", "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True})
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", **ADDRESS_ENV})
    def test_blocks_unapproved_country(self):
        ok, _ = check_outreach_compliance({"country": "Canada"})
        self.assertFalse(ok)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Canada", **ADDRESS_ENV})
    def test_blocks_canada_without_structured_consent_evidence(self):
        ok, _ = check_outreach_compliance({"country": "Canada", "consent_evidence": "the client said yes"})
        self.assertFalse(ok)

    def consent_lead(self, country):
        return {
            "country": country,
            "consent_evidence": {
                "source": "Inbound enquiry form",
                "method": "Express opt-in",
                "recorded_at": "2026-12-09T10:00:00Z",
            },
        }

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Canada", **ADDRESS_ENV})
    def test_allows_canada_only_with_recorded_consent_evidence(self):
        ok, reason = check_outreach_compliance(self.consent_lead("Canada"))
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Pakistan", **ADDRESS_ENV})
    def test_blocks_unsolicited_pakistan_outreach_without_consent(self):
        ok, _ = check_outreach_compliance({"country": "Pakistan"})
        self.assertFalse(ok)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Pakistan", **ADDRESS_ENV})
    def test_allows_pakistan_only_with_recorded_consent(self):
        ok, reason = check_outreach_compliance(self.consent_lead("Pakistan"))
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Germany", **ADDRESS_ENV})
    def test_germany_requires_recorded_consent(self):
        ok, reason = check_outreach_compliance({"country": "Germany"})
        self.assertFalse(ok)
        self.assertIn("consent evidence", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Australia", **ADDRESS_ENV})
    def test_australia_requires_recorded_consent(self):
        ok, reason = check_outreach_compliance({"country": "Australia"})
        self.assertFalse(ok)
        self.assertIn("consent evidence", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United Arab Emirates", **ADDRESS_ENV})
    def test_uae_requires_recorded_consent(self):
        ok, reason = check_outreach_compliance({"country": "United Arab Emirates"})
        self.assertFalse(ok)
        self.assertIn("consent evidence", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Singapore", **ADDRESS_ENV})
    def test_singapore_requires_recorded_consent(self):
        ok, reason = check_outreach_compliance({"country": "Singapore"})
        self.assertFalse(ok)
        self.assertIn("consent evidence", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Saudi Arabia", **ADDRESS_ENV})
    def test_saudi_arabia_requires_recorded_consent(self):
        ok, reason = check_outreach_compliance({"country": "Saudi Arabia"})
        self.assertFalse(ok)
        self.assertIn("consent evidence", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "New Zealand", **ADDRESS_ENV})
    def test_new_zealand_requires_recorded_consent(self):
        ok, reason = check_outreach_compliance({"country": "New Zealand"})
        self.assertFalse(ok)
        self.assertIn("consent evidence", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "France", **ADDRESS_ENV})
    def test_france_requires_role_relevant_informed_professional_contact(self):
        ok, reason = check_outreach_compliance({"country": "France", "subscriber_type": "corporate"})
        self.assertFalse(ok)
        self.assertIn("professional role", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "France", **ADDRESS_ENV})
    def test_france_allows_only_documented_role_relevant_b2b_contact(self):
        lead = {
            "country": "France",
            "subscriber_type": "corporate",
            "professional_role_relevance": True,
            "prior_information_provided": True,
            "no_objection_recorded": True,
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United Kingdom", **ADDRESS_ENV})
    def test_blocks_uk_without_corporate_and_lia(self):
        ok, _ = check_outreach_compliance({"country": "United Kingdom"})
        self.assertFalse(ok)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United Kingdom", **ADDRESS_ENV})
    def test_blocks_uk_boolean_lia_without_documented_assessment(self):
        lead = {"country": "GB", "country_code": "GB", "country_verified": True,
                "country_source": "openstreetmap_nominatim", "subscriber_type": "corporate",
                "professional_role_relevance": True,
                "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True,
                "legitimate_interest_assessed": True}
        ok, reason = check_outreach_compliance(lead)
        self.assertFalse(ok)
        self.assertIn("documented", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United Kingdom", **ADDRESS_ENV})
    def test_allows_uk_corporate_with_documented_lia(self):
        lead = {
            "country_code": "GB", "country_verified": True,
            "country_source": "openstreetmap_nominatim", "subscriber_type": "corporate",
            "professional_role_relevance": True,
            "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True,
            "legitimate_interests_assessment": {
                "status": "approved", "purpose": "Relevant B2B website audit",
                "necessity": "No less intrusive practical route identified",
                "balancing_test": "Rights and expectations reviewed; opt-out provided",
                "reviewed_by": "Compliance reviewer",
                "reviewed_at": "2026-12-09T10:00:00Z",
            },
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United Kingdom", **ADDRESS_ENV})
    def test_blocks_existing_uk_lia_without_specific_role_relevance(self):
        lead = {
            "country_code": "GB", "country_verified": True,
            "country_source": "openstreetmap_nominatim", "subscriber_type": "corporate",
            "email": "info@example.co.uk", "email_mx_verified": True,
            "public_email_evidence": True,
            "legitimate_interests_assessment": {
                "status": "approved", "purpose": "Relevant B2B website audit",
                "necessity": "No less intrusive practical route identified",
                "balancing_test": "Rights and expectations reviewed; opt-out provided",
                "reviewed_by": "Compliance reviewer",
                "reviewed_at": "2026-12-09T10:00:00Z",
            },
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertFalse(ok)
        self.assertIn("role-relevance", reason)

    @patch.dict(os.environ, {
        "OUTREACH_APPROVED_COUNTRIES": "United Kingdom",
        "BUSINESS_POSTAL_ADDRESS": "Verified Business Address",
        "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true",
        "UK_B2B_LIA_POLICY_APPROVED": "true",
        "UK_B2B_LIA_REVIEWER": "Compliance Owner",
        "UK_B2B_LIA_REVIEWED_AT": "2026-12-10T10:00:00Z",
    }, clear=False)
    def test_records_preapproved_campaign_lia_for_role_relevant_uk_corporate(self):
        lead = {
            "country_code": "GB", "country_verified": True,
            "country_source": "openstreetmap_nominatim",
            "subscriber_type": "corporate", "professional_role_relevance": True,
            "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True,
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertTrue(ok, reason)
        self.assertEqual(lead["legitimate_interests_assessment"]["status"], "approved")
        self.assertEqual(lead["legitimate_interests_assessment"]["reviewed_by"], "Compliance Owner")
        self.assertEqual(lead["legitimate_interests_assessment"]["policy_id"], "ummehiba-uk-corporate-b2b-lia-v1")

    @patch.dict(os.environ, {
        "OUTREACH_APPROVED_COUNTRIES": "United Kingdom",
        "BUSINESS_POSTAL_ADDRESS": "Verified Business Address",
        "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true",
        "UK_B2B_LIA_POLICY_APPROVED": "true",
        "UK_B2B_LIA_REVIEWER": "Compliance Owner",
        "UK_B2B_LIA_REVIEWED_AT": "2026-12-10T10:00:00Z",
    }, clear=False)
    def test_does_not_auto_approve_uk_lead_without_role_relevance(self):
        lead = {
            "country_code": "GB", "country_verified": True,
            "country_source": "openstreetmap_nominatim", "subscriber_type": "corporate",
            "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True,
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertFalse(ok)
        self.assertNotIn("legitimate_interests_assessment", lead)
        self.assertIn("role-relevance", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", **ADDRESS_ENV})
    def test_rejects_bare_us_code_without_osm_provenance(self):
        ok, reason = check_outreach_compliance({"country_code": "US"})
        self.assertFalse(ok)
        self.assertIn("OpenStreetMap", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", **ADDRESS_ENV}, clear=True)
    def test_us_corporate_can_spam_path_does_not_require_uk_lia_variables(self):
        lead = {
            "country": "US", "country_code": "US", "country_verified": True,
            "country_source": "verified_public_footer_address_phone",
            "subscriber_type": "corporate", "business_name": "Acme LLC",
            "public_business_address": "123 Main Street, Austin, TX 78701",
            "public_business_phone": "+1 512 555 0100",
            "email": "contact@example.com", "email_mx_verified": True,
            "public_email_evidence": True,
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertTrue(ok, reason)
        self.assertNotIn("legitimate_interests_assessment", lead)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", **ADDRESS_ENV})
    def test_us_requires_verified_mx_and_public_contact_evidence(self):
        lead = {"country": "United States", "subscriber_type": "corporate", "business_name": "Acme LLC", "public_business_address": "123 Main Street, Austin, TX 78701", "public_business_phone": "+1 512 555 0100", "email": "contact@example.com", "public_email_evidence": True}
        ok, reason = check_outreach_compliance(lead)
        self.assertFalse(ok)
        self.assertIn("verified MX", reason)


    def test_us_classifier_normalizes_source_title_and_subscriber_type(self):
        lead = {"source_title":"Tully Legal - Austin","subscriber_type":"Law Firm",
                "public_business_address":"123 Main Street, Austin, Texas 78701",
                "public_business_phone":"+1 (512) 555-0100","email":"contact@example.com",
                "email_mx_verified":True,"public_email_evidence":True}
        self.assertTrue(_is_us_corporate_business(lead))

    def test_us_classifier_accepts_full_state_names_and_commercial_practices(self):
        examples = [
            ("Miami Dental","Dental Practice","10 Main St, Miami, Florida 33101","+1 305 555 0100"),
            ("Arizona Comfort","HVAC Contractor","20 Oak Ave, Phoenix, Arizona 85001","+1 602 555 0100"),
            ("Texas Roofers","Roofing Contractor","30 Pine Rd, Dallas, TX 75201","+1 214 555 0100"),
        ]
        for name, category, address, phone in examples:
            self.assertTrue(_is_us_corporate_business({
                "source_title":name,"category":category,"public_business_address":address,
                "public_business_phone":phone,"email":"contact@example.com",
                "email_mx_verified":True,"public_email_evidence":True}), name)

    def test_us_classifier_rejects_invalid_nanp_phone(self):
        self.assertFalse(_is_us_corporate_business({
            "source_title":"Tully Legal","category":"Law Firm",
            "public_business_address":"123 Main Street, Austin, Texas 78701",
            "public_business_phone":"+1 112 155 0100","email":"contact@example.com",
            "email_mx_verified":True,"public_email_evidence":True}))


if __name__ == "__main__":
    unittest.main()
