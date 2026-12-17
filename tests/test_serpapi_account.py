import json
import os
import unittest
from unittest.mock import patch

from scraper import get_serpapi_account_info


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class TestSerpApiAccountInfo(unittest.TestCase):
    @patch.dict(os.environ, {"SERPAPI_API_KEY": "private-test-key"})
    @patch("scraper.safe_urlopen")
    def test_reads_quota_without_returning_sensitive_account_fields(self, mocked_open):
        mocked_open.return_value = FakeResponse({
            "plan_name": "Free Plan",
            "searches_per_month": 250,
            "this_month_usage": 17,
            "plan_searches_left": 233,
            "account_email": "private@example.com",
            "api_key": "private-test-key",
        })
        info = get_serpapi_account_info()
        self.assertEqual(info["plan_name"], "Free Plan")
        self.assertEqual(info["searches_per_month"], 250)
        self.assertEqual(info["this_month_usage"], 17)
        self.assertEqual(info["plan_searches_left"], 233)
        self.assertNotIn("account_email", info)
        self.assertNotIn("api_key", info)

    @patch.dict(os.environ, {}, clear=True)
    @patch("scraper.safe_urlopen")
    def test_missing_key_does_not_make_request(self, mocked_open):
        self.assertEqual(get_serpapi_account_info(), {})
        mocked_open.assert_not_called()


    @patch.dict(os.environ, {"SERPAPI_API_KEY": "private-test-key"})
    @patch("scraper.discover_overpass_b2b_leads", return_value=[{"domain": "example.org", "email": "hello@example.org"}])
    @patch("scraper.get_serpapi_account_info", return_value={"plan_searches_left": 20, "total_searches_left": 20})
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": [], "provider": "none"})
    @patch("scraper.safe_urlopen")
    def test_quota_guard_blocks_paid_search_at_twenty(self, mocked_open, mocked_ddg, mocked_account, mocked_overpass):
        from scraper import discover_verified_leads
        leads = discover_verified_leads(limit=1)
        self.assertEqual(leads[0]["domain"], "example.org")
        mocked_account.assert_called_once()
        mocked_overpass.assert_called_once()
        mocked_open.assert_not_called()

    @patch.dict(os.environ, {"SERPAPI_API_KEY": "private-test-key"})
    @patch("scraper.discover_overpass_b2b_leads", return_value=[])
    @patch("scraper.get_serpapi_account_info", return_value={})
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": [], "provider": "none"})
    @patch("scraper.safe_urlopen")
    def test_unknown_quota_fails_closed(self, mocked_open, mocked_ddg, mocked_account, mocked_overpass):
        from scraper import discover_verified_leads
        discover_verified_leads(limit=1)
        mocked_account.assert_called_once()
        mocked_overpass.assert_called_once()
        mocked_open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
