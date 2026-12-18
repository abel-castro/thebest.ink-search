import json
from pathlib import Path

from pydantic import BaseModel

DATA_DIR = Path(__file__).resolve().parent / "data"


class CategorySeed(BaseModel):
    """A category a professional can work in, for example a tattoo style."""

    name: str
    slug: str
    description: str = ""


class BusinessType(BaseModel):
    """Everything the pipeline needs to know about one kind of business.

    Each business type supplies the search terms, website checks and
    extraction instructions for the shared pipeline.
    """

    key: str
    business_label: str
    professional_label: str
    # Text sent to the map provider. "{place}" is replaced with the run's place.
    map_query: str
    # A website must contain one of these words to be accepted. A business
    # without any of them is most likely a different trade that the map
    # provider returned by mistake.
    relevance_keywords: tuple[str, ...]
    # Regular expressions matched against link text and href to find the page
    # that lists the people who work at the business.
    team_page_patterns: tuple[str, ...]
    # Trade-specific rules added to the extraction prompt.
    extraction_notes: str = ""
    # What "active_since" means for this trade, used in the prompt.
    active_since_meaning: str = "the year the person started working in this trade"
    categories_file: str | None = None

    def query_for(self, place: str) -> str:
        return self.map_query.format(place=place)

    def categories(self) -> list[CategorySeed]:
        if not self.categories_file:
            return []
        raw = json.loads((DATA_DIR / self.categories_file).read_text())
        return [CategorySeed.model_validate(item) for item in raw]
