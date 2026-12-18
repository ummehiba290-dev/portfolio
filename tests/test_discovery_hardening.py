import json
import os
import unittest
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

import scraper


class Response:
    status = 200
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, *args):
        return json.dumps([{
            "name": "Example Roofing LLC", "osm_type": "node", "osm_id": 123,
            "address": {"country_code": "us", "road": "Main Street", "house_number": "1",
                        "city": "Dallas", "state": "Texas", "postcode": "75001"},
            "extratags": {"website": "https://example-roofing.test"},
            "namedetails": {"name": "Example Roofing LLC"},
        }]).encode()


class DiscoveryHardeningTests(unittest.TestCase):
    @patch("scraper._fetch_text")
    def test_held_lead_enrichment_collects_public_profile_and_never_force_releases(self, mocked_fetch):
        complete = {
            "domain": "example-roofing.com", "website": "https://example-roofing.com",
            "email": "owner@example-roofing.com", "status": "PENDING_COMPLIANCE_REVIEW",
            "is_eligible": False, "outreach_ready": False,
        }
        incomplete = {
            "domain": "incomplete-roofing.com", "website": "https://incomplete-roofing.com",
            "email": "contact@incomplete-roofing.com", "status": "PENDING_COMPLIANCE_REVIEW",
            "is_eligible": False, "outreach_ready": False,
        }
        def page_for(url, timeout=6):
            if "example-roofing.com" in url:
                return ('<html><title>Example Roofing LLC</title><footer><address>'
                        '123 Main Street, Austin, TX 78701</address>'
                        '<a href="tel:+15125550123">Call</a></footer></html>')
            return "<html><title>Incomplete Roofing</title><body>Welcome</body></html>"
        mocked_fetch.side_effect = page_for

        complete_evidence = scraper.enrich_lead_public_profile(complete)
        incomplete_evidence = scraper.enrich_lead_public_profile(incomplete)

        self.assertTrue(complete_evidence["address"])
        self.assertEqual(complete["business_name"], "Example Roofing LLC")
        self.assertTrue(complete["public_business_phone"])
        self.assertEqual(complete["postal_code"], "78701")
        self.assertEqual(complete["status"], "PENDING_COMPLIANCE_REVIEW")
        self.assertEqual(incomplete_evidence["address"], "")
        self.assertEqual(incomplete.get("public_business_phone", ""), "")
        self.assertEqual(incomplete["status"], "PENDING_COMPLIANCE_REVIEW")
        self.assertFalse(incomplete["outreach_ready"])

    @patch("scraper.discover_osm_b2b_leads", return_value=[])
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": [], "provider": "duckduckgo"})
    @patch("scraper.safe_urlopen")
    @patch.dict(os.environ, {"SERPAPI_API_KEY": "must-never-be-used"}, clear=False)
    def test_keyless_cascade_uses_osm_and_ddg_without_serpapi(self, mocked_open, mocked_ddg, mocked_osm):
        from scraper import discover_verified_leads
        discover_verified_leads(query="dental clinic contact address Austin Texas", limit=2)
        mocked_osm.assert_called_once()
        mocked_ddg.assert_called()
        self.assertFalse(any("serpapi.com" in str(call) for call in mocked_open.call_args_list))

    def test_directory_aggregators_are_permanently_excluded(self):
        for host in ("yelp.com", "www.yelp.com", "clutch.co", "clearlyrated.com",
                     "yellowpages.com", "directory.example"):
            self.assertTrue(scraper._is_excluded_directory_result(host), host)
        self.assertFalse(scraper._is_excluded_directory_result("example-business.com"))

    @patch.dict(os.environ, {"GITHUB_RUN_NUMBER": "0"})
    @patch("scraper.is_valid_email_and_mx", return_value=True)
    @patch("scraper._email_sources_from_site", return_value=[{
        "email": "contact@example-roofing.test",
        "source_url": "https://example-roofing.test/contact",
        "source_type": "public_contact_page",
    }])
    @patch("scraper._country_and_subscriber_type_from_site", return_value=("", "corporate"))
    @patch("scraper.safe_urlopen", return_value=Response())
    def test_nominatim_poi_result_requires_public_site_contact_and_mx(
        self, mocked_open, country, contacts, mx
    ):
        leads = scraper.discover_osm_b2b_leads(limit=1)
        self.assertEqual(len(leads), 1)
        self.assertTrue(leads[0]["email_mx_verified"])
        self.assertEqual(leads[0]["discovery_source"], "openstreetmap_nominatim_search_api")
        request = mocked_open.call_args.args[0]
        params = parse_qs(urlparse(request.full_url).query)
        self.assertEqual(params["countrycodes"], ["us"])
        self.assertEqual(request.get_header("User-agent").split()[0], "UmmehibaLeadResearch/1.0")


if __name__ == "__main__":
    unittest.main()
