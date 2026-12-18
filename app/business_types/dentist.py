from business_types.base import BusinessType

# A second trade, to show that the pipeline does not depend on tattoos.
# It has not been tuned against real dental websites.
DENTIST = BusinessType(
    key="dentist",
    business_label="dental practice",
    professional_label="dentist",
    map_query="dentist in {place}",
    relevance_keywords=(
        "dentist",
        "dental",
        "teeth",
        "zahnarzt",
        "zahnärztin",
        "zahnmedizin",
        "dentista",
        "odontología",
    ),
    team_page_patterns=(
        r"team",
        r"our[- ](?:team|dentists?|doctors?)",
        r"dentists?",
        r"doctors?",
        r"staff",
        r"(?:ä|ae)rzte",
        r"equipo",
    ),
    extraction_notes=(
        "Return only dentists and orthodontists. Leave out assistants, "
        "receptionists, hygienists and other staff."
    ),
    active_since_meaning="the year the person started practising as a dentist",
    categories_file="dentist_categories.json",
)
