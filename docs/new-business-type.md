# Add a business type

This example shows how to find nail studios and the nail artists who work there.

## 1. Define the business type

Create `app/business_types/nail.py` with the search terms and extraction rules for nail studios.

```python
from business_types.base import BusinessType

NAIL = BusinessType(
    key="nail",
    business_label="nail studio",
    professional_label="nail artist",
    map_query="nail studio in {place}",
    relevance_keywords=("nail", "nails", "manicure", "nagel", "uñas"),
    team_page_patterns=(r"team", r"artists?", r"our[- ]team", r"equipo"),
    extraction_notes="Return only people who do nails. Leave out reception staff.",
    active_since_meaning="the year the person started doing nails professionally",
    categories_file="nail_categories.json",
)
```

| Field | Used in | Tip |
| --- | --- | --- |
| `map_query` | step 1, the text sent to the map provider | Try the query in Google Maps by hand first and look at what comes back |
| `relevance_keywords` | step 3, keyword check | Include the words in every language of your area. Too few words reject good businesses, too general words let other trades through |
| `team_page_patterns` | step 3, finding the team page | Regular expressions, matched without case against the link text and address |
| `extraction_notes` | the prompt | Say who to leave out. This is where most of the quality comes from |
| `active_since_meaning` | the prompt | |
| `categories_file` | categories | A JSON list in `app/business_types/data/` |

## 2. List the categories

Save the specialties in `app/business_types/data/nail_categories.json`.

```json
[
  {"name": "Gel Nails", "slug": "gel-nails", "description": "..."},
  {"name": "Nail Art", "slug": "nail-art", "description": "..."}
]
```

Slugs must be unique across all business types.

## 3. Register it

Import `NAIL` and add it to `BUSINESS_TYPES` in `app/business_types/__init__.py`.

```python
from business_types.nail import NAIL

BUSINESS_TYPES = {
    business_type.key: business_type for business_type in (TATTOO, DENTIST, NAIL)
}
```

`Business`, `Category` and `DiscoveryRun` use the registry to populate the
choices for `business_type`. Create and apply the migrations, then load the
new categories.

```sh
uv run python app/manage.py makemigrations
uv run python app/manage.py migrate
uv run python app/manage.py load_business_type nail
```

## 4. Try it

```sh
uv run python app/manage.py run_discovery nail "Graz, Austria"
```

Check the run logs in Django admin to see which rules need adjusting.

- If relevant sites show "Website does not match the business type", add keywords.
- If a site lists people the pipeline missed, check the team page link and
  add a pattern that matches it.
- If the model includes the wrong people, make `extraction_notes` more precise.

The pipeline code does not need to change.

## Changing the stored fields

If your trade needs other data per person, for example the languages a dentist
speaks:

1. add the field to `ProfessionalData` in
   [`app/discovery/extraction.py`](../app/discovery/extraction.py) and describe
   it in `build_prompt`;
2. add the field to `Professional` in
   [`app/directory/models.py`](../app/directory/models.py) and create a
   migration;
3. copy it in `_create_professional` in
   [`app/discovery/pipeline.py`](../app/discovery/pipeline.py);
4. add it to `ProfessionalSerializer` to show it in the API.
