import pytest

from discovery.extraction import build_prompt
from verticals import VERTICALS, get_vertical


def test_every_vertical_has_categories_and_unique_slugs():
    for vertical in VERTICALS.values():
        slugs = [category.slug for category in vertical.categories()]
        assert slugs, vertical.key
        assert len(slugs) == len(set(slugs)), vertical.key


def test_query_for_inserts_the_place():
    assert (
        get_vertical("dentist").query_for("Graz, Austria") == "dentist in Graz, Austria"
    )


def test_unknown_vertical():
    with pytest.raises(ValueError, match="Known verticals"):
        get_vertical("plumber")


def test_prompt_uses_only_words_of_its_vertical():
    prompt = build_prompt(
        text="Website text",
        vertical=get_vertical("dentist"),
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
        vertical=get_vertical("tattoo"),
        categories=["Blackwork"],
    )

    assert isinstance(data, BusinessData)
    assert data.professionals[0].first_name == "Ada"
