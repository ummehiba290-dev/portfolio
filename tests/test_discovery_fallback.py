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

    def test_fallback_network_failure_returns_no_fabricated_results(self):
        with patch("discovery_fallback.safe_urlopen", side_effect=TimeoutError("offline")):
            self.assertEqual(duckduckgo_search_payload("businesses UK")["organic_results"], [])


if __name__ == "__main__":
    unittest.main()
