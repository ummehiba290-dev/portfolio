import os
import tempfile
import unittest
from unittest.mock import patch

import scraper


class TestScraperPublicEvidence(unittest.TestCase):
    def test_role_relevance_only_for_functional_business_mailboxes(self):
        for address in ("it@example.co.uk", "webmaster@example.co.uk",
                        "security@example.co.uk", "digital-team@example.co.uk",
                        "ecommerce@example.co.uk"):
            with self.subTest(address=address):
                self.assertTrue(scraper._is_role_relevant_business_mailbox(address))
        for address in ("info@example.co.uk", "hello@example.co.uk",
                        "contact@example.co.uk", "admin@example.co.uk",
                        "support@example.co.uk", "jane.doe@example.co.uk"):
            with self.subTest(address=address):
                self.assertFalse(scraper._is_role_relevant_business_mailbox(address))
        for address in ("director@example.co.uk", "owner@example.co.uk",
                        "cto@example.co.uk", "partner@example.co.uk",
                        "marketing@example.co.uk", "dr@example.co.uk",
                        "clinic@example.co.uk", "office@example.co.uk",
                        "practice@example.co.uk", "law@example.co.uk"):
            with self.subTest(address=address):
                self.assertTrue(scraper._is_role_relevant_business_mailbox(address))


    @patch.object(scraper, "_fetch_text")
    def test_marks_contact_page_email_as_public_contact_evidence(self, fetch):
        def response(url, timeout=5):
            if url.endswith("/contact"):
                return "<p>Contact us: sales@example.co.uk</p>"
            return "<p>Welcome</p>"
        fetch.side_effect = response
        sources = scraper._email_sources_from_site("https://example.co.uk")
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["email"], "sales@example.co.uk")
        self.assertEqual(sources[0]["source_type"], "public_contact_page")
        self.assertTrue(sources[0]["source_url"].endswith("/contact"))

    @patch.object(scraper, "_fetch_text")
    def test_extracts_plain_html_footer_address_and_phone(self, fetch):
        fetch.side_effect = lambda url, timeout=5: (
            '<footer class="site-footer"><p>+1 (415) 555-0134</p><p>123 Market Street, San Francisco, CA 94105</p></footer>'
            if url.rstrip("/") == "https://plainbiz.com" else ""
        )
        evidence = scraper._public_contact_evidence_from_site("https://plainbiz.com")
        self.assertIn("123 Market Street", evidence["address"])
        self.assertIn("San Francisco", evidence["address"])
        self.assertTrue(evidence["phone"].startswith("+1"))

    @patch.object(scraper, "_country_and_subscriber_type_from_site", return_value=("United States", "corporate"))
    @patch.object(scraper, "_public_postal_address_from_site", return_value="")
    @patch.object(scraper, "_public_contact_evidence_from_site", return_value={
        "address": "123 Market Street, San Francisco, CA 94105",
        "phone": "+1 415 555 0134",
        "source_url": "https://plainbiz.com/contact",
    })
    @patch.object(scraper, "verify_business_country", return_value={
        "country": "US", "country_name": "United States", "country_verified": True,
        "country_source": "openstreetmap_nominatim_business_address",
        "country_tld_hint": "", "country_tld_hint_only": False, "country_evidence": {},
    })
    def test_refresh_html_address_uses_nominatim_not_structured_country(
        self, verify, contact, jsonld, metadata
    ):
        result = scraper.refresh_public_country_evidence("plainbiz.com")
        verify.assert_called_once_with(
            "plainbiz.com",
            "123 Market Street, San Francisco, CA 94105",
            structured_country="",
            public_phone="+1 415 555 0134", public_footer=True,
        )
        self.assertTrue(result["country_verified"])
        self.assertEqual(result["public_business_phone"], "+1 415 555 0134")

    def test_extracts_city_state_zip_from_footer_contact_text(self):
        evidence = scraper._extract_plain_html_contact_evidence(
            '<footer><p>123 Main Street, Austin, TX 78701</p><p>+1 512 555 0100</p></footer>'
        )
        self.assertIn("Austin, TX 78701", evidence["address"])
        self.assertEqual(evidence["state"], "TX")
        self.assertEqual(evidence["postal_code"], "78701")
        self.assertIn("Austin", evidence["city"])

    def test_extracts_full_state_name_and_city_from_footer(self):
        evidence = scraper._extract_plain_html_contact_evidence(
            '<footer><p>123 Main Street, Austin, Texas 78701</p><p>+1 512 555 0100</p></footer>'
        )
        self.assertIn("Austin, Texas 78701", evidence["address"])
        self.assertEqual(evidence["state"], "TEXAS")
        self.assertEqual(evidence["postal_code"], "78701")
        self.assertEqual(evidence["city"], "Austin")

    def test_contact_page_body_address_is_parsed_without_footer_markup(self):
        evidence = scraper._extract_plain_html_contact_evidence(
            "<main><h1>Contact</h1><p>123 Market Street, San Francisco, CA 94105</p>"
            "<p>Phone: +1 415 555 0134</p></main>",
            include_body=True,
        )
        self.assertIn("123 Market Street", evidence["address"])
        self.assertTrue(evidence["phone"].startswith("+1"))

    def test_excludes_directories_and_portals(self):
        for domain in (
            "tradeindia.com", "f6s.com", "educba.com", "directory-example.com",
            "clearlyrated.com", "clutch.co", "yelp.com", "yellowpages.com",
            "avvo.com", "findlaw.com", "lawyers.com", "thumbtack.com", "bbb.org",
            "superlawyers.com", "expertise.com",
        ):
            with self.subTest(domain=domain):
                self.assertTrue(scraper._is_excluded_directory_result(domain))
        self.assertFalse(scraper._is_excluded_directory_result("acmeconsulting.com", "Acme Consulting"))

    @patch.object(scraper, "_fetch_text")
    def test_homepage_email_is_not_mislabeled_as_contact_page_evidence(self, fetch):
        def response(url, timeout=5):
            if url.rstrip("/") == "https://testbusiness.com":
                return "<p>hello@testbusiness.com</p>"
            return ""
        fetch.side_effect = response
        sources = scraper._email_sources_from_site("https://testbusiness.com")
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["source_type"], "public_website")


if __name__ == "__main__":
    unittest.main()
