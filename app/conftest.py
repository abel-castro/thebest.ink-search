import httpx
import pytest

from directory.models import Business, Category, Professional, VisibilityStatus
from discovery.extraction import DemoExtractor
from discovery.pipeline import PipelineServices
from maps.demo import DemoMapsProvider
from maps.interface import Coordinates
from scraping.fetch import PageFetcher
from scraping.providers import DemoScrapingProvider


def offline_http_client() -> httpx.Client:
    """An HTTP client that never reaches the network: every request fails to connect."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline in tests", request=request)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture
def demo_services() -> PipelineServices:
    return PipelineServices(
        maps=DemoMapsProvider(),
        fetcher=PageFetcher(
            fallback=DemoScrapingProvider(),
            user_agent="tests",
            http=offline_http_client(),
        ),
        extractor=DemoExtractor(),
    )


@pytest.fixture
def tattoo_categories(db):
    from django.core.management import call_command

    call_command("load_business_type", "tattoo", stdout=None)
    return Category.objects.filter(business_type="tattoo")


SALZBURG = Coordinates(lat=47.8, long=13.045)
VIENNA = Coordinates(lat=48.2082, long=16.3738)


@pytest.fixture
def make_business(db):
    def make(
        name="Studio",
        *,
        business_type="tattoo",
        at=SALZBURG,
        status=VisibilityStatus.LISTED,
        **fields,
    ):
        return Business.objects.create(
            name=name,
            business_type=business_type,
            location=at.to_point(),
            visibility_status=status,
            **fields,
        )

    return make


@pytest.fixture
def make_professional(db):
    def make(
        business,
        first_name="Alex",
        *,
        status=VisibilityStatus.LISTED,
        categories=(),
        **fields,
    ):
        professional = Professional.objects.create(
            business=business, first_name=first_name, visibility_status=status, **fields
        )
        professional.categories.set(categories)
        return professional

    return make
