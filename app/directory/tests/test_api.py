import pytest
from rest_framework.test import APIClient

from conftest import SALZBURG, VIENNA
from directory.models import Category, Place, VisibilityStatus

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def directory(make_business, make_professional, tattoo_categories):
    blackwork = Category.objects.get(slug="blackwork")
    realism = Category.objects.get(slug="realism")

    salzburg = make_business("Salzburg Ink", country_code="AT")
    vienna = make_business("Vienna Ink", at=VIENNA, country_code="AT")
    hidden = make_business("Not Checked Yet", status=VisibilityStatus.DISCOVERED)
    dental = make_business(
        "Salzburg Dental", business_type="dentist", country_code="AT"
    )

    make_professional(salzburg, "Ada", categories=[blackwork])
    make_professional(salzburg, "Ben", categories=[realism])
    make_professional(salzburg, "Hidden", status=VisibilityStatus.DISCOVERED)
    make_professional(vienna, "Cleo", categories=[blackwork])
    make_professional(hidden, "Dora", categories=[blackwork])
    make_professional(dental, "Emil")
    return {"salzburg": salzburg, "hidden": hidden}


def names(response, key="name"):
    assert response.status_code == 200, response.content
    return [item[key] for item in response.json()["results"]]


def test_business_list_shows_listed_businesses_only(api, directory):
    assert names(api.get("/api/studios/")) == [
        "Salzburg Dental",
        "Salzburg Ink",
        "Vienna Ink",
    ]


def test_business_list_filters(api, directory):
    assert names(api.get("/api/studios/?business_type=dentist")) == ["Salzburg Dental"]
    assert names(api.get("/api/studios/?styles=realism")) == ["Salzburg Ink"]
    assert names(api.get("/api/studios/?country_code=de")) == []


def test_business_detail_lists_its_listed_professionals(api, directory):
    response = api.get("/api/studios/salzburg-ink/")

    assert response.status_code == 200
    body = response.json()
    assert body["business_type"] == "tattoo"
    assert [p["first_name"] for p in body["professionals"]] == ["Ada", "Ben"]
    assert body["location"] == {"lat": SALZBURG.lat, "long": SALZBURG.long}
    assert body["distance_km"] is None


def test_hidden_business_has_no_detail_page(api, directory):
    assert api.get("/api/studios/not-checked-yet/").status_code == 404


def test_businesses_nearby_are_sorted_by_distance(api, directory):
    response = api.get(
        f"/api/studios/nearby/?lat={SALZBURG.lat}&long={SALZBURG.long}&radius=300"
    )

    assert names(response) == ["Salzburg Dental", "Salzburg Ink", "Vienna Ink"]
    distances = [item["distance_km"] for item in response.json()["results"]]
    assert distances[0] == 0
    assert 240 < distances[-1] < 260


def test_businesses_nearby_with_radius_and_filters(api, directory):
    base = f"/api/studios/nearby/?lat={SALZBURG.lat}&long={SALZBURG.long}"

    assert names(api.get(f"{base}&radius=10&business_type=tattoo")) == ["Salzburg Ink"]
    assert names(api.get(f"{base}&radius=300&styles=blackwork")) == [
        "Salzburg Ink",
        "Vienna Ink",
    ]


def test_professionals_nearby(api, directory):
    base = f"/api/artists/nearby/?lat={VIENNA.lat}&long={VIENNA.long}"

    assert names(api.get(f"{base}&radius=5"), "first_name") == ["Cleo"]
    response = api.get(f"{base}&radius=300&styles=blackwork")
    assert names(response, "first_name") == ["Cleo", "Ada"]
    assert response.json()["results"][1]["business"]["name"] == "Salzburg Ink"


def test_professionals_nearby_filter_by_business_type(api, directory):
    response = api.get(
        "/api/artists/nearby/",
        {"lat": SALZBURG.lat, "long": SALZBURG.long, "business_type": "tattoo"},
    )

    assert names(response, "first_name") == ["Ada", "Ben"]
    artist = response.json()["results"][0]
    assert artist["business"]["business_type"] == "tattoo"
    assert artist["categories"][0]["business_type"] == "tattoo"


def test_professional_list_hides_people_of_hidden_businesses(api, directory):
    assert names(api.get("/api/artists/"), "first_name") == [
        "Ada",
        "Ben",
        "Cleo",
        "Emil",
    ]


@pytest.mark.parametrize(
    "query",
    [
        "lat=47.8",
        "lat=abc&long=13",
        "lat=91&long=13",
        "lat=47.8&long=13&radius=0.5",
        "lat=47.8&long=13&radius=1000",
        "lat=47.8&long=13&business_type=plumber",
    ],
)
def test_nearby_rejects_bad_parameters(api, query):
    assert api.get(f"/api/studios/nearby/?{query}").status_code == 400


def test_categories(api, tattoo_categories):
    Category.objects.create(business_type="dentist", name="Braces", slug="braces")
    response = api.get("/api/styles/?business_type=tattoo")

    assert response.status_code == 200
    assert len(response.json()) == tattoo_categories.count()
    assert all(item["business_type"] == "tattoo" for item in response.json())


def test_place_search(api):
    Place.objects.create(
        name="Salzburg",
        slug="salzburg",
        country_code="AT",
        location=SALZBURG.to_point(),
        is_featured=True,
    )
    Place.objects.create(
        name="Oberndorf bei Salzburg",
        slug="oberndorf",
        country_code="AT",
        location=SALZBURG.to_point(),
    )

    response = api.get("/api/places/search/?q=salz")

    assert [place["name"] for place in response.json()] == [
        "Salzburg",
        "Oberndorf bei Salzburg",
    ]
    assert api.get("/api/places/search/").status_code == 400


def test_schema_and_health(api):
    assert api.get("/api/schema/").status_code == 200
    assert api.get("/ready/").json() == {"status": "ok"}
