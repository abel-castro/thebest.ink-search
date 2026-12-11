from maps.demo import DemoMapsProvider
from maps.google import PLACE_DETAIL_FIELDS, GoogleMapsProvider


class FakeGoogleClient:
    def __init__(self, pages, place_response=None):
        self.pages = pages
        self.place_response = place_response
        self.places_calls = []
        self.place_calls = []

    def places(self, *, query, page_token=None):
        self.places_calls.append((query, page_token))
        return self.pages[len(self.places_calls) - 1]

    def place(self, *, place_id, fields):
        self.place_calls.append((place_id, fields))
        return self.place_response


def raw_place(place_id, lat=47.8, lng=13.0):
    return {
        "name": f"Studio {place_id}",
        "formatted_address": "Street 1, 5020 Salzburg, Austria",
        "place_id": place_id,
        "geometry": {"location": {"lat": lat, "lng": lng}},
    }


def test_search_follows_next_page_tokens():
    client = FakeGoogleClient(
        pages=[
            {"results": [raw_place("a")], "next_page_token": "token-1"},
            {"results": [raw_place("b"), raw_place("c")]},
        ]
    )
    sleeps = []
    provider = GoogleMapsProvider(client=client, sleep=sleeps.append)

    results = provider.search("tattoo studio in Salzburg")

    assert [result.provider_id for result in results] == ["a", "b", "c"]
    assert client.places_calls == [
        ("tattoo studio in Salzburg", None),
        (None, "token-1"),
    ]
    assert sleeps == [2]
    assert results[0].location.lat == 47.8


def test_search_keeps_results_without_geometry_but_without_location():
    raw = raw_place("a")
    del raw["geometry"]
    provider = GoogleMapsProvider(client=FakeGoogleClient(pages=[{"results": [raw]}]))

    assert provider.search("x")[0].location is None


def test_details_reads_website_phone_and_country():
    client = FakeGoogleClient(
        pages=[],
        place_response={
            "result": {
                "website": "https://studio.test/",
                "formatted_phone_number": "0662 123",
                "address_components": [
                    {"short_name": "Salzburg", "types": ["locality"]},
                    {"short_name": "AT", "types": ["country", "political"]},
                ],
            }
        },
    )
    details = GoogleMapsProvider(client=client).details("abc")

    assert details.website == "https://studio.test/"
    assert details.phone == "0662 123"
    assert details.country_code == "AT"
    assert client.place_calls == [("abc", PLACE_DETAIL_FIELDS)]


def test_details_returns_none_without_result():
    provider = GoogleMapsProvider(client=FakeGoogleClient(pages=[], place_response={}))
    assert provider.details("abc") is None


def test_demo_provider_matches_the_trade_in_the_query():
    provider = DemoMapsProvider()

    tattoo = provider.search("tattoo studio in Salzburg")
    dentist = provider.search("dentist in Salzburg")

    assert {place.provider_id for place in tattoo} >= {
        "demo-inkwell",
        "demo-black-pine",
    }
    assert [place.provider_id for place in dentist] == ["demo-moenchsberg-dental"]
    assert provider.details("demo-inkwell").website == "https://inkwell-tattoo.example/"
    assert provider.details("unknown") is None
