from verticals.base import CategorySeed, Vertical
from verticals.dentist import DENTIST
from verticals.tattoo import TATTOO

VERTICALS: dict[str, Vertical] = {
    vertical.key: vertical for vertical in (TATTOO, DENTIST)
}


def get_vertical(key: str) -> Vertical:
    try:
        return VERTICALS[key]
    except KeyError:
        known = ", ".join(sorted(VERTICALS))
        raise ValueError(
            f"Unknown vertical '{key}'. Known verticals: {known}."
        ) from None


def vertical_choices() -> list[tuple[str, str]]:
    return [(key, vertical.business_label) for key, vertical in VERTICALS.items()]


__all__ = ["CategorySeed", "Vertical", "VERTICALS", "get_vertical", "vertical_choices"]
