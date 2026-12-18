from business_types.base import BusinessType, CategorySeed
from business_types.dentist import DENTIST
from business_types.tattoo import TATTOO

BUSINESS_TYPES: dict[str, BusinessType] = {
    business_type.key: business_type for business_type in (TATTOO, DENTIST)
}


def get_business_type(key: str) -> BusinessType:
    try:
        return BUSINESS_TYPES[key]
    except KeyError:
        known = ", ".join(sorted(BUSINESS_TYPES))
        raise ValueError(
            f"Unknown business type '{key}'. Known business types: {known}."
        ) from None


def business_type_choices() -> list[tuple[str, str]]:
    return [
        (key, business_type.business_label)
        for key, business_type in BUSINESS_TYPES.items()
    ]


__all__ = [
    "CategorySeed",
    "BusinessType",
    "BUSINESS_TYPES",
    "get_business_type",
    "business_type_choices",
]
