from urllib.parse import parse_qs, urlparse

import scraper


class _EmptyNominatimResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, *_args):
        return b"[]"


def test_osm_rotation_contains_all_requested_markets_and_cities():
    markets = scraper.OSM_MARKET_ROTATION
    assert {item[0] for item in markets} == {"US", "GB", "CA", "AU", "AE"}
    cities = {item[2].split(",")[0] for item in markets}
    assert cities == {
        "New York", "Los Angeles", "Chicago", "Houston", "Phoenix", "Dallas", "Miami", "Atlanta",
        "London", "Birmingham", "Manchester", "Leeds", "Glasgow", "Bristol",
        "Toronto", "Vancouver", "Montreal", "Calgary", "Ottawa",
        "Sydney", "Melbourne", "Brisbane", "Perth", "Dubai", "Abu Dhabi",
    }


def test_osm_rotation_uses_persistent_workflow_run_number(monkeypatch):
    requests = []
    monkeypatch.setattr(scraper, "safe_urlopen", lambda request, timeout=25: (requests.append(request) or _EmptyNominatimResponse()))
    samples = {
        0: ("us", "New York"),
        8: ("gb", "London"),
        14: ("ca", "Toronto"),
        19: ("au", "Sydney"),
        23: ("ae", "Dubai"),
    }
    for run_number, expected in samples.items():
        monkeypatch.setenv("GITHUB_RUN_NUMBER", str(run_number))
        scraper.discover_osm_b2b_leads(limit=1)
        query = parse_qs(urlparse(requests[-1].full_url).query)
        assert query["countrycodes"][0] == expected[0]
        assert expected[1].lower() in query["q"][0].lower()


def test_generic_switchboards_are_not_role_relevance_evidence():
    for address in (
        "info@practice.co.uk", "hello@clinic.ae", "contact@firm.ca",
        "admin@practice.co.uk", "support@clinic.ae",
    ):
        assert scraper._is_role_relevant_business_mailbox(address) is False


def test_specific_professional_roles_are_role_relevant_across_markets():
    for address in (
        "director@practice.co.uk", "owner@clinic.ae", "partner@firm.ca",
        "marketing@practice.co.uk", "dr@clinic.ae", "office@firm.ca",
    ):
        assert scraper._is_role_relevant_business_mailbox(address) is True
    assert scraper._is_role_relevant_business_mailbox("person@gmail.com") is False
