import json
import os
import unittest
from unittest.mock import patch

import scraper


class _Response:
    status = 200
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size=-1):
        return json.dumps(self.payload).encode("utf-8")


class OSMCountryNameMappingTests(unittest.TestCase):
    def test_nominatim_country_name_maps_to_iso2_when_code_missing(self):
        place = {
            "osm_type": "node", "osm_id": 123, "name": "Sydney Dental Practice",
            "address": {
                "country": "Australia", "road": "George Street",
                "city": "Sydney", "state": "New South Wales",
                "postcode": "2000",
            },
            "extratags": {
                "website": "https://sydneydental.example",
                "addr:street": "George Street", "addr:city": "Sydney",
                "addr:state": "New South Wales", "addr:postcode": "2000",
                "contact:phone": "+61 2 0000 0000",
            },
            "namedetails": {"name": "Sydney Dental Practice"},
        }
        with patch.dict(os.environ, {"GITHUB_RUN_NUMBER": "19"}, clear=False):
            with patch("scraper.safe_urlopen", return_value=_Response([place])):
                with patch("scraper._country_and_subscriber_type_from_site", return_value=("Australia", "corporate")):
                    with patch("scraper._email_sources_from_site", return_value=[{
                        "email": "clinic@sydneydental.example",
                        "source_url": "https://sydneydental.example/contact",
                        "source_type": "public_contact_page",
                    }]):
                        with patch("scraper.is_valid_email_and_mx", return_value=True):
                            leads = scraper.discover_osm_b2b_leads(limit=1)
        self.assertEqual(len(leads), 1)
        lead = leads[0]
        self.assertEqual(lead["country_code"], "AU")
        self.assertTrue(lead["country_verified"])
        self.assertEqual(lead["osm_metadata"]["state"], "New South Wales")
        self.assertEqual(lead["osm_metadata"]["postal_code"], "2000")
        self.assertEqual(lead["osm_metadata"]["phone"], "+61 2 0000 0000")


if __name__ == "__main__":
    unittest.main()
