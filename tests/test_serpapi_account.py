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


    @patch.dict(os.environ, {"SERPAPI_API_KEY": "private-test-key", "GITHUB_RUN_NUMBER": "0"})
    @patch("scraper._regional_overpass_fallback", return_value=[{
        "domain": "example.org", "email": "hello@example.org", "country_verified": True
    }])
    @patch("scraper.get_serpapi_account_info", return_value={"plan_searches_left": 20, "total_searches_left": 20})
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": [], "provider": "none"})
    @patch("scraper.safe_urlopen")
    def test_quota_guard_blocks_paid_search_and_uses_rotating_market_overpass(self, mocked_open, mocked_ddg, mocked_account, mocked_regional):
        from scraper import discover_verified_leads
        leads = discover_verified_leads(query="dentist New York NY official website", limit=1)
        self.assertEqual(leads[0]["domain"], "example.org")
        mocked_account.assert_called_once()
        mocked_regional.assert_called_once_with("US", "United States", "New York, New York", "amenity=dentist", 1)
        mocked_open.assert_not_called()

    @patch.dict(os.environ, {"SERPAPI_API_KEY": "private-test-key", "GITHUB_RUN_NUMBER": "0"})
    @patch("scraper._regional_overpass_fallback", return_value=[])
    @patch("scraper.get_serpapi_account_info", return_value={})
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": [], "provider": "none"})
    @patch("scraper.safe_urlopen")
    def test_unknown_quota_fails_closed(self, mocked_open, mocked_ddg, mocked_account, mocked_regional):
        from scraper import discover_verified_leads
        discover_verified_leads(query="dentist New York NY official website", limit=1)
        mocked_account.assert_called_once()
        mocked_regional.assert_called_once()
        mocked_open.assert_not_called()

    def test_remaining_quota_preserves_zero_and_uses_conservative_minimum(self):
        from scraper import serpapi_remaining_searches
        self.assertEqual(serpapi_remaining_searches({"plan_searches_left": 0, "total_searches_left": 90}), 0)
        self.assertEqual(serpapi_remaining_searches({"plan_searches_left": 22, "total_searches_left": 30}), 22)
        self.assertIsNone(serpapi_remaining_searches({"plan_searches_left": None, "total_searches_left": "unknown"}))

    def test_paid_search_reserve_is_consistent_and_fails_closed(self):
        from scraper import serpapi_paid_search_allowed
        self.assertFalse(serpapi_paid_search_allowed({"plan_searches_left": 20}))
        self.assertTrue(serpapi_paid_search_allowed({"plan_searches_left": 21}))
        self.assertFalse(serpapi_paid_search_allowed({}))
        self.assertFalse(serpapi_paid_search_allowed({"plan_searches_left": 26}, safety_reserve=26))
        self.assertTrue(serpapi_paid_search_allowed({"plan_searches_left": 26}, safety_reserve=25))


if __name__ == "__main__":
    unittest.main()
