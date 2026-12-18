"""Turn the text of a business website into structured data with a language model."""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from django.conf import settings
from django.utils import timezone
from pydantic import BaseModel, EmailStr

from business_types import BusinessType

if TYPE_CHECKING:
    from pydantic_ai.models import Model

SYSTEM_PROMPT = (
    "You are a precise data extraction assistant. Extract ONLY information that the "
    "source text states. Never invent, assume or guess. If a value is missing, leave "
    "the field empty."
)


class ProfessionalData(BaseModel):
    first_name: str = ""
    last_name: str = ""
    about: str = ""
    email: str = ""
    phone: str = ""
    instagram: str = ""
    facebook: str = ""
    categories: list[str] = []
    active_since: int | None = None


class BusinessData(BaseModel):
    email: EmailStr | None = None
    about: str = ""
    professionals: list[ProfessionalData] = []


class Extractor(Protocol):
    def extract(
        self, *, text: str, business_type: BusinessType, categories: list[str]
    ) -> BusinessData: ...


def build_prompt(
    *, text: str, business_type: BusinessType, categories: list[str], current_year: int
) -> str:
    """Build extraction instructions for the website using the selected business type."""
    category_list = ", ".join(categories) if categories else "(none)"
    return (
        f"Extract {business_type.business_label} and {business_type.professional_label} data "
        "from the website text below.\n\n"
        f"Current year: {current_year}\n"
        f"Available categories: {category_list}\n\n"
        "BUSINESS:\n"
        "- email: only if the text states it.\n"
        f"- about: a short description of the {business_type.business_label} in 1 to 3 "
        "sentences, in English. Use facts about the business only, such as when it was "
        "founded and what it focuses on. Do not copy menu items, opening hours or "
        "legal notices. Write in the third person.\n\n"
        f"PROFESSIONALS: return every {business_type.professional_label} who works there.\n"
        f"{business_type.extraction_notes}\n"
        "For each one:\n"
        "- first_name, last_name, email, phone: only if the text states them.\n"
        "- instagram and facebook: full URLs like https://instagram.com/<handle>/.\n"
        f"- active_since: {business_type.active_since_meaning}. If the text gives a "
        f"duration such as '10 years', use {current_year} minus the duration.\n"
        "- categories: names from the available categories list that the text "
        "clearly mentions for this person. Leave out anything uncertain.\n"
        "- about: a short biography in English and in the third person, using only "
        "facts from the text.\n\n"
        f"Website text:\n{text}"
    )


class LLMExtractor:
    """Calls the model named in settings.EXTRACTION_MODEL through pydantic-ai.

    pydantic-ai validates the answer against BusinessData and asks the model
    again when the answer does not fit, so callers always get typed data.
    """

    def __init__(self, model: "str | Model | None" = None):
        from pydantic_ai import Agent

        self.agent = Agent(
            model or settings.EXTRACTION_MODEL,
            output_type=BusinessData,
            system_prompt=SYSTEM_PROMPT,
            model_settings={"temperature": 0},
        )

    def extract(
        self, *, text: str, business_type: BusinessType, categories: list[str]
    ) -> BusinessData:
        prompt = build_prompt(
            text=text,
            business_type=business_type,
            categories=categories,
            current_year=timezone.now().year,
        )
        result = self.agent.run_sync(prompt)
        return BusinessData.model_validate(result.output)


DEMO_EXTRACTIONS_FILE = Path(__file__).resolve().parent / "demo_extractions.json"


class DemoExtractor:
    """Returns recorded answers for the fictional demo websites, so a run needs no API key.

    The answer is picked by the website host that appears in the text, for
    example "inkwell-tattoo.example". Text from any other website gets an
    empty answer. This shows the shape of the data, not the quality of a model.
    """

    def __init__(self, answers_file: Path = DEMO_EXTRACTIONS_FILE):
        self.answers = json.loads(answers_file.read_text())

    def extract(
        self, *, text: str, business_type: BusinessType, categories: list[str]
    ) -> BusinessData:
        for host, answer in self.answers.items():
            if host in text:
                return BusinessData.model_validate(answer)
        return BusinessData()


def get_extractor() -> Extractor:
    if settings.EXTRACTION_MODEL == "demo":
        return DemoExtractor()
    return LLMExtractor()
