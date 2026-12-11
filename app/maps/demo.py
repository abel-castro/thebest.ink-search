import json
from pathlib import Path

from maps.interface import MapsProvider, PlaceDetails, PlaceResult

DEMO_PLACES_FILE = Path(__file__).resolve().parent / "demo_places.json"


class DemoMapsProvider(MapsProvider):
    """Returns fictional businesses from demo_places.json, so the pipeline runs without a key.

    A business is returned when its "matches" word appears in the query, so
    "tattoo studio in Salzburg" returns the tattoo studios and "dentist in
    Salzburg" returns the dental practices. The place in the query is ignored.
    """

    provider_type = "demo"

    def __init__(self, places_file: Path = DEMO_PLACES_FILE):
        self.places = json.loads(places_file.read_text())

    def search(self, query: str) -> list[PlaceResult]:
        query = query.lower()
        return [
            PlaceResult.model_validate(place["result"])
            for place in self.places
            if place["matches"] in query
        ]

    def details(self, provider_id: str) -> PlaceDetails | None:
        for place in self.places:
            if place["result"]["provider_id"] == provider_id:
                return PlaceDetails.model_validate(place["details"])
        return None
