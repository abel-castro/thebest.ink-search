from abc import ABC, abstractmethod

from django.contrib.gis.geos import Point
from pydantic import BaseModel

SRID = 4326  # WGS-84, the system used by GPS, Google Maps and PostGIS geography


class InvalidCoordinates(ValueError):
    pass


class Coordinates(BaseModel):
    lat: float
    long: float

    def to_point(self) -> Point:
        if not (-180 <= self.long <= 180 and -90 <= self.lat <= 90):
            raise InvalidCoordinates(
                f"Invalid coordinates: lat={self.lat}, long={self.long}"
            )
        return Point(x=self.long, y=self.lat, srid=SRID)


class PlaceResult(BaseModel):
    """One business returned by a text search on the map."""

    name: str
    address: str
    provider_id: str
    location: Coordinates | None = None


class PlaceDetails(BaseModel):
    """The extra fields asked for each business, one request per business."""

    website: str = ""
    phone: str = ""
    country_code: str | None = None


class MapsProvider(ABC):
    """A map service that can find businesses by text and return their details."""

    provider_type: str

    @abstractmethod
    def search(self, query: str) -> list[PlaceResult]:
        """Return all businesses that match a text query like "dentist in Vienna"."""

    @abstractmethod
    def details(self, provider_id: str) -> PlaceDetails | None:
        """Return website, phone and country of one business."""
