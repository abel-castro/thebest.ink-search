from business_types.base import BusinessType

TATTOO = BusinessType(
    key="tattoo",
    business_label="tattoo studio",
    professional_label="tattoo artist",
    map_query="tattoo studio in {place}",
    relevance_keywords=(
        "tattoo",
        "tattoos",
        "tatuaje",
        "tatuajes",
        "tätowierung",
        "tätowierungen",
        "tatowierung",
    ),
    team_page_patterns=(
        r"artists?",
        r"team",
        r"meet[- ](?:the[- ])?(?:team|artists?)",
        r"our[- ](?:team|artists?)",
        r"about[- ](?:us|our[- ])?(?:team|artists?)",
        r"staff",
        r"crew",
        r"tattooers?",
        r"tattooist",
        r"k(?:ü|ue)nstler",
        r"tatuadores?",
    ),
    extraction_notes=(
        "Tell resident and guest artists apart and return the resident ones only. "
        "Resident artists are permanent staff or regular team members. Guest "
        "artists are temporary or visiting ('guest', 'guest spot', 'visiting "
        "artist'): leave them out completely. If it is unclear, treat the artist "
        "as a resident."
    ),
    active_since_meaning="the year the artist started tattooing",
    categories_file="tattoo_categories.json",
)
