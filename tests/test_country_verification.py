import json
import os
import tempfile
import unittest
from unittest.mock import patch

import country_verification as cv


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return json.dumps(self.payload).encode("utf-8")


class TestCountryVerification(unittest.TestCase):
    def setUp(self):
        cv._CACHE.clear()
        cv._LAST_REQUEST_AT = None

    def test_targeted_tld_hints_are_not_claimed_as_verified(self):
        self.assertEqual(cv.country_hint_from_domain("shop.co.uk"), "GB")
        self.assertEqual(cv.country_hint_from_domain("company.com.au"), "AU")
        self.assertEqual(cv.country_hint_from_domain("company.ca"), "CA")
        self.assertEqual(cv.country_hint_from_domain("company.ae"), "AE")
        self.assertEqual(cv.country_hint_from_domain("company.com"), "")
        self.assertEqual(cv.country_hint_from_search_query("US small business website audit"), "US")
        self.assertEqual(cv.country_hint_from_search_query("UK corporate technology firms"), "GB")
        self.assertEqual(cv.country_hint_from_search_query("Canadian B2B companies"), "CA")
        self.assertEqual(cv.country_hint_from_search_query("Australian software agencies"), "AU")
        self.assertEqual(cv.country_hint_from_search_query("Dubai UAE business services"), "AE")

    def test_extracts_public_postal_address_from_jsonld(self):
        page = '''<script type="application/ld+json">
        {"@type":"Organization","address":{"@type":"PostalAddress",
        "streetAddress":"10 Main Road","addressLocality":"London",
        "postalCode":"SW1A 1AA","addressCountry":"United Kingdom"}}
        </script>'''
        address = cv.public_postal_address_from_jsonld(page)
        self.assertIn("10 Main Road", address)
        self.assertIn("London", address)

    @patch.object(cv, "safe_urlopen")
    def test_osm_address_result_sets_verified_country_and_keeps_tld_hint(self, mocked):
        cv._CACHE.clear()
        mocked.return_value = FakeResponse([{"address": {"country_code": "gb", "country": "United Kingdom"}}])
        result = cv.verify_business_country("example.co.uk", "10 Main Road, London, SW1A 1AA")
        self.assertEqual(result["country"], "GB")
        self.assertTrue(result["country_verified"])
        self.assertEqual(result["country_source"], "openstreetmap_nominatim_business_address")
        self.assertEqual(result["country_tld_hint"], "GB")

    @patch.object(cv, "safe_urlopen", side_effect=OSError("offline"))
    @patch.object(cv.time, "sleep")
    def test_osm_failure_retries_but_does_not_promote_tld_hint(self, mocked_sleep, mocked):
        cv._CACHE.clear()
        result = cv.verify_business_country("example.co.uk", "10 Main Road, London, SW1A 1AA")
        self.assertEqual(result["country"], "")
        self.assertFalse(result["country_verified"])
        self.assertTrue(result["country_tld_hint_only"])
        self.assertEqual(mocked.call_count, cv.MAX_LOOKUP_ATTEMPTS)
        self.assertNotIn("10 main road, london, sw1a 1aa", cv._CACHE)


    @patch.object(cv, "safe_urlopen")
    @patch.object(cv.time, "sleep")
    def test_transient_osm_failure_retries_then_caches_structured_verified_evidence(self, mocked_sleep, mocked):
        cv._CACHE.clear()
        mocked.side_effect = [OSError("temporary network issue"),
                              FakeResponse([{"address": {"country_code": "gb", "country": "United Kingdom"}}])]
        result = cv.verify_business_country("example.co.uk", "10 Main Road, London, SW1A 1AA")
        self.assertTrue(result["country_verified"])
        self.assertEqual(result["country_evidence"]["country"], "GB")
        self.assertEqual(result["country_evidence"]["source"], "openstreetmap_nominatim_business_address")
        self.assertEqual(mocked.call_count, 2)
        mocked_sleep.assert_called_once()

    def test_verified_osm_country_code_passes_country_check_but_requires_documented_lia(self):
        from compliance import check_outreach_compliance
        lead = {
            "country": "", "country_code": "GB", "country_verified": True,
            "country_source": "openstreetmap_nominatim_structured_result",
            "subscriber_type": "corporate",
            "professional_role_relevance": True,
            "email": "contact@example.com", "email_mx_verified": True, "public_email_evidence": True,
            "legitimate_interests_assessment": {
                "status": "approved", "purpose": "Relevant B2B website audit",
                "necessity": "No less intrusive practical route identified",
                "balancing_test": "Rights, expectations and safeguards reviewed",
                "reviewed_by": "Compliance reviewer",
                "reviewed_at": "2026-12-09T10:00:00Z",
            },
        }
        with patch.dict(os.environ, {
            "OUTREACH_APPROVED_COUNTRIES": "US,GB,CA,AU,AE",
            "BUSINESS_POSTAL_ADDRESS": "Verified Business Address",
            "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true",
        }, clear=False):
            allowed, reason = check_outreach_compliance(lead)
        self.assertTrue(allowed, reason)

    def test_unverified_country_code_is_not_trusted(self):
        from compliance import check_outreach_compliance
        lead = {"country_code": "GB", "country_verified": False,
                "country_source": "openstreetmap_nominatim"}
        allowed, reason = check_outreach_compliance(lead)
        self.assertFalse(allowed)
        self.assertIn("country", reason.lower())


    @patch.object(cv, "safe_urlopen", side_effect=OSError("Nominatim offline"))
    @patch.object(cv.time, "sleep")
    def test_schema_org_public_business_address_fallback_is_verified(self, mocked_sleep, mocked):
        result = cv.verify_business_country(
            "example.co.uk",
            "10 Main Road, London, SW1A 1AA, United Kingdom",
            structured_country="United Kingdom",
        )
        self.assertEqual(result["country"], "GB")
        self.assertTrue(result["country_verified"])
        self.assertEqual(result["country_source"], "schema_org_public_business_address")
        self.assertEqual(result["country_evidence"]["source"], "schema_org_public_business_address")
        mocked.assert_not_called()
        mocked_sleep.assert_not_called()


    @patch.object(cv, "safe_urlopen", side_effect=OSError("Nominatim rate limited"))
    @patch.object(cv.time, "sleep")
    def test_verified_footer_us_address_and_phone_fallback(self, _sleep, _osm):
        result = cv.verify_business_country(
            "example.com", "123 Main Street, Austin, TX 78701",
            public_phone="+1 512 555 0100", public_footer=True,
        )
        self.assertEqual(result["country"], "US")
        self.assertTrue(result["country_verified"])
        self.assertEqual(result["country_source"], "verified_us_state_zip_phone")

    @patch.object(cv, "safe_urlopen", side_effect=OSError("Nominatim rate limited"))
    @patch.object(cv.time, "sleep")
    def test_verified_footer_uk_postcode_and_phone_fallback(self, _sleep, _osm):
        result = cv.verify_business_country(
            "example.com", "10 High Street, London, SW1A 1AA",
            public_phone="+44 20 7946 0000", public_footer=True,
        )
        self.assertEqual(result["country"], "GB")
        self.assertTrue(result["country_verified"])

    def test_state_name_zip_and_plus_one_phone_verify_us_after_geocoder_failure(self):
        self.assertEqual(cv.infer_country_from_verified_public_footer(
            "123 Main Street, Austin, Texas 78701", "+1 512 555 0100"
        ), ("US", "United States"))

    def test_state_zip_with_local_ten_digit_nanp_phone_verifies_us(self):
        self.assertEqual(cv.infer_country_from_verified_public_footer(
            "123 Main Street, Austin, TX 78701", "512 555 0100"
        ), ("US", "United States"))

    def test_state_zip_without_phone_is_not_enough(self):
        self.assertEqual(cv.infer_country_from_verified_public_footer(
            "123 Main Street, Austin, TX 78701", ""
        ), ("", ""))

    def test_footer_country_inference_requires_correlated_signals(self):
        self.assertEqual(cv.infer_country_from_verified_public_footer(
            "Austin, TX 78701", "+1 512 555 0100"
        ), ("US", "United States"))
        self.assertEqual(cv.infer_country_from_verified_public_footer(
            "London, SW1A 1AA", "+44 20 7946 0000"
        ), ("GB", "United Kingdom"))

    def test_tld_hint_alone_never_becomes_verified_country(self):
        result = cv.verify_business_country("example.co.uk", "", structured_country="")
        self.assertEqual(result["country"], "")
        self.assertFalse(result["country_verified"])
        self.assertEqual(result["country_tld_hint"], "GB")
        self.assertTrue(result["country_tld_hint_only"])

    def test_country_lookup_cache_persists_between_workflow_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            cache_path = os.path.join(directory, "country_cache.json")
            original_path = cv.CACHE_FILE
            try:
                cv.CACHE_FILE = cache_path
                cv._CACHE.clear()
                cv._CACHE["10 main road, london"] = ("GB", "United Kingdom")
                cv._save_persistent_cache()
                cv._CACHE.clear()
                cv._load_persistent_cache()
                self.assertEqual(cv._CACHE["10 main road, london"]["country"], "GB")
                self.assertEqual(cv._CACHE["10 main road, london"]["source"], "openstreetmap_nominatim_business_address")
            finally:
                cv.CACHE_FILE = original_path
                cv._CACHE.clear()



class TestStalledCrmCountryRefresh(unittest.TestCase):
    @patch("scraper.verify_business_country", return_value={
        "country": "GB", "country_name": "United Kingdom",
        "country_verified": True,
        "country_source": "openstreetmap_nominatim_business_address",
        "country_evidence": {"country": "GB", "source": "openstreetmap_nominatim_business_address"},
    })
    @patch("scraper._country_and_subscriber_type_from_site", return_value=("", ""))
    @patch("scraper._public_postal_address_from_site", return_value="")
    def test_refresh_geocodes_saved_crm_address_without_structured_country(
        self, _address_lookup, _country_lookup, mocked_verify
    ):
        import scraper
        result = scraper.refresh_public_country_evidence(
            "example.com", "10 Main Road, London, SW1A 1AA", ""
        )
        mocked_verify.assert_called_once_with(
            "example.com", "10 Main Road, London, SW1A 1AA", structured_country="",
            public_phone="", public_footer=False,
        )
        self.assertTrue(result["country_verified"])
        self.assertEqual(result["country"], "GB")
        self.assertEqual(result["public_business_address"], "10 Main Road, London, SW1A 1AA")


if __name__ == "__main__":
    unittest.main()
