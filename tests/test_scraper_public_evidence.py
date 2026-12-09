import os
import tempfile
import unittest
from unittest.mock import patch

import scraper


class TestScraperPublicEvidence(unittest.TestCase):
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
