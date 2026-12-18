import pytest

from business_types import BUSINESS_TYPES, get_business_type
from discovery.extraction import build_prompt


def test_every_business_type_has_categories_and_unique_slugs():
    for business_type in BUSINESS_TYPES.values():
        slugs = [category.slug for category in business_type.categories()]
        assert slugs, business_type.key
        assert len(slugs) == len(set(slugs)), business_type.key


def test_query_for_inserts_the_place():
    assert (
        get_business_type("dentist").query_for("Graz, Austria")
        == "dentist in Graz, Austria"
    )


def test_unknown_business_type():
    with pytest.raises(ValueError, match="Known business types"):
        get_business_type("plumber")


def test_prompt_uses_only_words_of_its_business_type():
    prompt = build_prompt(
        text="Website text",
        business_type=get_business_type("dentist"),
        categories=["Orthodontics"],
        current_year=2026,
    )

    assert "dentist" in prompt
    assert "Orthodontics" in prompt
    assert "tattoo" not in prompt.lower()
    assert prompt.endswith("Website text")


def test_llm_extractor_returns_typed_data():
    from pydantic_ai.models.test import TestModel

    from discovery.extraction import BusinessData, LLMExtractor

    model = TestModel(
        custom_output_args={
            "about": "A studio.",
            "professionals": [{"first_name": "Ada", "categories": ["Blackwork"]}],
        }
    )
    extractor = LLMExtractor(model=model)

    data = extractor.extract(
        text="Ada does blackwork.",
        business_type=get_business_type("tattoo"),
        categories=["Blackwork"],
    )

    assert isinstance(data, BusinessData)
    assert data.professionals[0].first_name == "Ada"
