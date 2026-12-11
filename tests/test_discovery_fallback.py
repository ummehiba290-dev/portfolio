import os
import unittest
from unittest.mock import patch

from discovery_fallback import duckduckgo_search_payload
from scraper import discover_verified_leads


class DuckDuckGoFallbackTests(unittest.TestCase):
    def test_parses_real_result_links_from_html(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, *args):
                return b'<a class="result__a" href="https://example.com/contact">Example Company</a>'
        with patch("discovery_fallback.safe_urlopen", return_value=Response()):
            payload = duckduckgo_search_payload("US SMB official company website")
        self.assertEqual(payload["organic_results"][0]["link"], "https://example.com/contact")
        self.assertEqual(payload["organic_results"][0]["title"], "Example Company")

    @patch.dict(os.environ, {}, clear=True)
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": []})
    def test_missing_serpapi_key_uses_keyless_fallback(self, mocked_ddg):
        self.assertEqual(discover_verified_leads("small business United States", limit=2), [])
        mocked_ddg.assert_called_once()

    @patch.dict(os.environ, {}, clear=True)
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": []})
    def test_three_market_queries_each_use_keyless_fallback(self, mocked_ddg):
        from scraper import MAX_SEARCH_QUERIES
        self.assertEqual(MAX_SEARCH_QUERIES, 3)
        query = "US SMB official site||UK SMB official site||Canada SMB official site"
        self.assertEqual(discover_verified_leads(query, limit=3), [])
        self.assertEqual(mocked_ddg.call_count, 3)

    @patch.dict(os.environ, {"SERPAPI_API_KEY": "configured"}, clear=True)
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": []})
    def test_unreserved_search_uses_ddg_even_when_serpapi_key_exists(self, mocked_ddg):
        self.assertEqual(
            discover_verified_leads("Australia SMB||UAE SMB||US SMB", limit=3, use_serpapi=False),
            [],
        )
        self.assertEqual(mocked_ddg.call_count, 3)

    def test_fallback_network_failure_returns_no_fabricated_results(self):
        with patch("discovery_fallback.safe_urlopen", side_effect=TimeoutError("offline")):
            self.assertEqual(duckduckgo_search_payload("businesses UK")["organic_results"], [])


if __name__ == "__main__":
    unittest.main()
