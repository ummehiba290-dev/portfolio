import unittest
from unittest.mock import patch
import overpass_discovery as od


class TestOverpassDiscovery(unittest.TestCase):
    def test_parser_maps_domain_and_postal_address(self):
        rows = od.parse_overpass_elements([{"type":"node","id":7,"tags":{
            "name":"Example Office","website":"https://www.example.org",
            "addr:street":"Market Street","addr:city":"San Francisco",
            "addr:state":"CA","addr:postcode":"94103"}}])
        self.assertEqual(rows[0]["domain"], "example.org")
        self.assertEqual(rows[0]["postal_address"]["street"], "Market Street")
        self.assertTrue(rows[0]["postal_verified"])
        self.assertEqual(rows[0]["source"], "openstreetmap_overpass_website_tag")

    def test_postal_verification_requires_street_and_city_or_postcode(self):
        row = od.parse_overpass_elements([{"tags":{"website":"example.org","addr:street":"Main"}}])[0]
        self.assertFalse(row["postal_verified"])

    @patch.object(od, "_request_json", side_effect=[TimeoutError(), [{"type":"way","id":1,"tags":{"website":"example.org"}}]])
    def test_mirror_failover(self, mocked):
        result = od.fetch_overpass_elements()
        self.assertEqual(len(result), 1)
        self.assertEqual(mocked.call_count, 2)

    @patch.object(od, "_request_json", side_effect=TimeoutError())
    def test_all_mirrors_fail_gracefully(self, mocked):
        self.assertEqual(od.fetch_overpass_elements(), [])
        self.assertEqual(mocked.call_count, len(od.OVERPASS_MIRRORS))


if __name__ == "__main__":
    unittest.main()
