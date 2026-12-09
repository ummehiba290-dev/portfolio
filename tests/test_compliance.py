import os
import unittest
from unittest.mock import patch

from compliance import check_outreach_compliance


class TestOutreachCompliance(unittest.TestCase):
    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", "BUSINESS_POSTAL_ADDRESS": "Registered business mailbox, City, ZIP", "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true"})
    def test_allows_approved_us_market_with_sender_address(self):
        ok, reason = check_outreach_compliance({"country": "United States"})
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", "BUSINESS_POSTAL_ADDRESS": ""})
    def test_blocks_without_postal_address(self):
        ok, _ = check_outreach_compliance({"country": "United States"})
        self.assertFalse(ok)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", "BUSINESS_POSTAL_ADDRESS": "Registered business mailbox, City, ZIP"})
    def test_blocks_unverified_postal_address(self):
        ok, reason = check_outreach_compliance({"country": "United States"})
        self.assertFalse(ok)
        self.assertIn("not been explicitly verified", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "US", "BUSINESS_POSTAL_ADDRESS": "Registered business mailbox, City, ZIP", "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true"})
    def test_normalises_country_codes(self):
        ok, reason = check_outreach_compliance({"country": "United States"})
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United States", "BUSINESS_POSTAL_ADDRESS": "Business mailbox"})
    def test_blocks_unapproved_country(self):
        ok, _ = check_outreach_compliance({"country": "Canada"})
        self.assertFalse(ok)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Canada", "BUSINESS_POSTAL_ADDRESS": "Business mailbox"})
    def test_blocks_canada_without_structured_consent_evidence(self):
        ok, _ = check_outreach_compliance({"country": "Canada", "consent_evidence": "the client said yes"})
        self.assertFalse(ok)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Canada", "BUSINESS_POSTAL_ADDRESS": "Business mailbox", "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true"})
    def test_allows_canada_only_with_recorded_consent_evidence(self):
        lead = {
            "country": "Canada",
            "consent_evidence": {
                "source": "Website contact form",
                "method": "Express opt-in",
                "recorded_at": "2026-12-09T10:00:00Z",
            },
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Pakistan", "BUSINESS_POSTAL_ADDRESS": "Business mailbox"})
    def test_blocks_unsolicited_pakistan_outreach_without_consent(self):
        ok, _ = check_outreach_compliance({"country": "Pakistan"})
        self.assertFalse(ok)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Pakistan", "BUSINESS_POSTAL_ADDRESS": "Business mailbox", "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true"})
    def test_allows_pakistan_only_with_recorded_consent(self):
        lead = {
            "country": "Pakistan",
            "consent_evidence": {
                "source": "Inbound enquiry form",
                "method": "Express opt-in",
                "recorded_at": "2026-12-09T10:00:00Z",
            },
        }
        ok, reason = check_outreach_compliance(lead)
        self.assertTrue(ok, reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "Germany", "BUSINESS_POSTAL_ADDRESS": "Business mailbox"})
    def test_holds_country_without_implemented_policy_even_if_allowlisted(self):
        ok, reason = check_outreach_compliance({"country": "Germany"})
        self.assertFalse(ok)
        self.assertIn("no reviewed country-specific outreach policy", reason)

    @patch.dict(os.environ, {"OUTREACH_APPROVED_COUNTRIES": "United Kingdom", "BUSINESS_POSTAL_ADDRESS": "Business mailbox"})
    def test_blocks_uk_without_corporate_and_lia(self):
        ok, _ = check_outreach_compliance({"country": "United Kingdom"})
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
