import time
from typing import Any, Protocol

from maps.interface import Coordinates, MapsProvider, PlaceDetails, PlaceResult

# Ask Google for these fields only. Each extra field can cost more, and the
# pipeline uses nothing else from the details response.
PLACE_DETAIL_FIELDS = ["address_component", "formatted_phone_number", "website"]

# Google needs a short moment before a next_page_token becomes valid.
NEXT_PAGE_DELAY_SECONDS = 2


class GoogleMapsClient(Protocol):
    def places(
        self, *, query: str | None, page_token: str | None = None
    ) -> dict[str, Any]: ...

    def place(self, *, place_id: str, fields: list[str]) -> dict[str, Any]: ...


class GoogleMapsProvider(MapsProvider):
    """Uses the Places API "Text Search" and "Place Details" through the googlemaps package."""

    provider_type = "google"

    def __init__(self, client: GoogleMapsClient, sleep=time.sleep):
        self.client = client
        self.sleep = sleep

    def search(self, query: str) -> list[PlaceResult]:
        response = self.client.places(query=query)
        results = [self._to_place(raw) for raw in response.get("results", [])]

        # Text Search returns at most 20 results per page and up to 3 pages.
        while "next_page_token" in response:
            self.sleep(NEXT_PAGE_DELAY_SECONDS)
            response = self.client.places(
                query=None, page_token=response["next_page_token"]
            )
            results.extend(self._to_place(raw) for raw in response.get("results", []))

        return results

    def details(self, provider_id: str) -> PlaceDetails | None:
        response = self.client.place(place_id=provider_id, fields=PLACE_DETAIL_FIELDS)
        if not response or "result" not in response:
            return None

        result = response["result"]
        return PlaceDetails(
            website=result.get("website", ""),
            phone=result.get("formatted_phone_number", ""),
            country_code=self._country_code(result.get("address_components", [])),
        )

    @staticmethod
    def _to_place(raw: dict[str, Any]) -> PlaceResult:
        location = raw.get("geometry", {}).get("location")
        return PlaceResult(
            name=raw.get("name", ""),
            address=raw.get("formatted_address", ""),
            provider_id=raw.get("place_id", ""),
            location=Coordinates(lat=location["lat"], long=location["lng"])
            if location
            else None,
        )

    @staticmethod
    def _country_code(address_components: list[dict[str, Any]]) -> str | None:
        for component in address_components:
            if "country" in component.get("types", []):
                return component.get("short_name")
        return None
