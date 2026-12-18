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
    @patch("scraper.discover_osm_b2b_leads", return_value=[])
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": []})
    def test_missing_serpapi_key_uses_keyless_fallback(self, mocked_ddg, mocked_osm):
        self.assertEqual(discover_verified_leads("small business United States", limit=2), [])
        mocked_osm.assert_called_once()
        self.assertEqual(mocked_ddg.call_count, 4)

    @patch.dict(os.environ, {}, clear=True)
    @patch("scraper.discover_osm_b2b_leads", return_value=[])
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": []})
    def test_five_market_queries_each_use_keyless_fallback(self, mocked_ddg, mocked_osm):
        from scraper import MAX_SEARCH_QUERIES
        self.assertEqual(MAX_SEARCH_QUERIES, 5)
        query = "US SMB official site||UK SMB official site||Canada SMB official site||Australia SMB official site||UAE SMB official site"
        self.assertEqual(discover_verified_leads(query, limit=3), [])
        self.assertEqual(mocked_ddg.call_count, 5)

    @patch.dict(os.environ, {"SERPAPI_API_KEY": "configured"}, clear=True)
    @patch("scraper.discover_osm_b2b_leads", return_value=[])
    @patch("scraper.duckduckgo_search_payload", return_value={"organic_results": []})
    def test_unreserved_search_uses_ddg_even_when_serpapi_key_exists(self, mocked_ddg, mocked_osm):
        self.assertEqual(
            discover_verified_leads("Australia SMB||UAE SMB||US SMB", limit=3, use_serpapi=False),
            [],
        )
        self.assertEqual(mocked_ddg.call_count, 5)

    def test_empty_hunter_query_rotates_through_five_queries_without_aborting(self):
        from pipeline_watchdog import recover_until_compliant
        attempted = []
        events = []
        queries = ["US", "UK", "CA", "AU", "AE"]
        result = recover_until_compliant(
            queries,
            lambda query: attempted.append(query) or [],
            lambda lead: True,
            target=2,
            max_queries=5,
            events=events,
            label="Hunter test",
        )
        self.assertEqual(result, [])
        self.assertEqual(attempted, queries)
        self.assertTrue(any("rotating query" in event for event in events))
        self.assertTrue(any("exhausted" in event for event in events))
        from boardroom import notify_engine_self_healed
        with patch("boardroom._post_discord", return_value=True) as discord_post:
            self.assertTrue(notify_engine_self_healed("Hunter", "EmptyResults", 0, 0, webhook_url="https://discord.example/webhook"))
        payload = discord_post.call_args.args[1]
        self.assertIn("⚠️ Hunter encountered EmptyResults. Isolated and skipped.", payload["content"])
        self.assertIn("0/0 leads still queued.", payload["content"])
        self.assertEqual(payload["allowed_mentions"], {"parse": []})

    def test_fallback_network_failure_returns_no_fabricated_results(self):
        with patch("discovery_fallback.safe_urlopen", side_effect=TimeoutError("offline")):
            self.assertEqual(duckduckgo_search_payload("businesses UK")["organic_results"], [])


if __name__ == "__main__":
    unittest.main()


class ParserRegressionTests(unittest.TestCase):
    def test_ddg_lite_result_anchor_is_extracted(self):
        from discovery_fallback import _Parser
        parser = _Parser("ddg-lite")
        parser.feed('<a class="result-link" href="https://example.org">Example Org</a>')
        self.assertEqual(parser.results[0]["title"], "Example Org")

    def test_bing_nested_h2_anchor_is_extracted(self):
        from discovery_fallback import _Parser
        parser = _Parser("bing")
        parser.feed('<li class="b_algo"><h2><a href="https://example.net">Example Net</a></h2></li>')
        self.assertEqual(parser.results[0]["link"], "https://example.net")

    def test_bing_tracking_url_is_decoded(self):
        import base64
        from discovery_fallback import _Parser
        encoded = "a1" + base64.urlsafe_b64encode(b"https://example.com/page").decode().rstrip("=")
        parser = _Parser("bing")
        parser.feed(f'<h2><a href="https://www.bing.com/ck/a?u={encoded}">Example</a></h2>')
        self.assertEqual(parser.results[0]["link"], "https://example.com/page")

    def test_provider_rotation_skips_http_202_challenge(self):
        class Response:
            def __init__(self, status, body): self.status=status; self.body=body
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, *args): return self.body
        responses = [
            Response(202, b"<html>challenge</html>"),
            Response(200, b'<a class="result-link" href="https://example.org">Example</a>'),
        ]
        with patch("discovery_fallback.safe_urlopen", side_effect=responses):
            payload = duckduckgo_search_payload("dentist Austin")
        self.assertEqual(payload["provider"], "ddg-lite")
        self.assertEqual(payload["organic_results"][0]["link"], "https://example.org")


class NominatimPoiRegressionTests(unittest.TestCase):
    def test_nominatim_query_uses_poi_category_and_city_without_cookies(self):
        from urllib.parse import urlparse, parse_qs
        from scraper import discover_osm_b2b_leads
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, *args): return b"[]"
        with patch.dict(os.environ, {"GITHUB_RUN_NUMBER": "0"}), \
             patch("scraper.safe_urlopen", return_value=Response()) as mocked:
            self.assertEqual(discover_osm_b2b_leads(limit=2), [])
        request = mocked.call_args.args[0]
        params = parse_qs(urlparse(request.full_url).query)
        self.assertIn("dentist", params["q"][0])
        self.assertNotIn("amenity=", params["q"][0])
        self.assertIn("New York", params["q"][0])
        self.assertEqual(params["countrycodes"], ["us"])
        self.assertNotIn("Cookie", request.headers)
