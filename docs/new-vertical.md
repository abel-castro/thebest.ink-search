# Adding your own trade

A trade is called a "vertical" in the code. This example adds nail studios.

## 1. Describe the trade

Create `app/verticals/nail.py`:

```python
from verticals.base import Vertical

NAIL = Vertical(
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

What each field is for:

| Field | Used in | Tip |
| --- | --- | --- |
| `map_query` | step 1, the text sent to the map provider | Try the query in Google Maps by hand first and look at what comes back |
| `relevance_keywords` | step 3, keyword check | Include the words in every language of your area. Too few words reject good businesses, too general words let other trades through |
| `team_page_patterns` | step 3, finding the team page | Regular expressions, matched without case against the link text and address |
| `extraction_notes` | the prompt | Say who to leave out. This is where most of the quality comes from |
| `active_since_meaning` | the prompt | |
| `categories_file` | categories | A JSON list in `app/verticals/data/` |

## 2. List the categories

Create `app/verticals/data/nail_categories.json`:

```json
[
  {"name": "Gel Nails", "slug": "gel-nails", "description": "..."},
  {"name": "Nail Art", "slug": "nail-art", "description": "..."}
]
```

Slugs must be unique across all verticals.

## 3. Register it

Add it to `VERTICALS` in `app/verticals/__init__.py`:

```python
from verticals.nail import NAIL

VERTICALS = {vertical.key: vertical for vertical in (TATTOO, DENTIST, NAIL)}
```

The vertical is a choice on three model fields, so create a migration:

```sh
uv run python app/manage.py makemigrations
uv run python app/manage.py migrate
uv run python app/manage.py load_vertical nail
```

## 4. Try it

```sh
uv run python app/manage.py run_discovery nail "Graz, Austria"
```

Then read the logs of the run in the admin. Typical changes after the first
run:

- Many results are "Website does not match the vertical": add keywords.
- Professionals are missing although the website lists them: the team page was
  not found. Look at the link text on that website and add a pattern.
- Wrong people are created: make `extraction_notes` more precise.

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
