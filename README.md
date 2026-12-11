# thebest.ink-search

A Django project that builds a directory of local businesses and the people who
work there, with no manual data entry:

1. It asks a map provider (Google Maps) for businesses of one trade in one place,
   for example "tattoo studio in Salzburg, Austria".
2. It asks the map provider for the website of each business.
3. It reads each website and lets a language model return structured data: a
   short description of the business, and the name, contact data and
   specialities of each person who works there.
4. It stores the result in PostGIS and serves it through a public, read-only
   search API ("tattoo artists who do blackwork within 10 km of me").

The example trade is tattoo studios and tattoo artists. The pipeline itself does
not know about tattoos: everything specific to a trade lives in one small file.
A second example, dental practices, is included to show this. Nail studios,
barbers or physiotherapists work the same way.

## Where this comes from

This code was part of the private repository of
[TheBest.Ink](https://thebest.ink), a platform for tattoo artists. TheBest.Ink
started as a public search engine for tattoo artists, and this pipeline filled
that search engine with studios and artists.

The project then changed its focus. TheBest.Ink is now a business tool for
artists and studios, and the public search and the discovery of studios are not
needed anymore. Instead of deleting the code, it was extracted into this
repository and made open source, so that others can see how such a pipeline
works and use it for their own ideas.

Compared with the private code, this version:

- uses generic names (`Business`, `Professional`, `Category`) instead of
  `Studio`, `Artist` and `Style`, and moves every tattoo-specific word into
  [`app/verticals/tattoo.py`](app/verticals/tattoo.py);
- keeps only the pipeline and the public search API. Accounts, profile claims,
  booking, reviews and ranking were part of the product, not of the pipeline,
  and are left out;
- stores descriptions in English only. The original asked the model for German,
  English and Spanish and stored them with `django-modeltranslation`;
- adds demo providers, so the whole pipeline runs without any API key.

No real business or person data is included. The demo businesses and websites
are fictional and use the reserved `.example` domain.

## How it works

```
 DiscoveryRun(vertical="tattoo", place="Salzburg, Austria")
        │
        ▼
 1. find_businesses ── MapsProvider.search("tattoo studio in Salzburg, Austria")
        │               new Business rows, status "discovered"
        ▼
 2. fetch_details ──── MapsProvider.details(place_id) → website, phone, country
        │
        ▼
 3. extract_professionals, for each business with a website:
        │   PageFetcher: plain HTTP request, fallback to Zyte or a browser
        │   html → text, check for bot protection pages
        │   check the text for keywords of the trade (else: "rejected")
        │   find and fetch the team page ("/team", "/artists", ...)
        │   Extractor: language model → BusinessData (pydantic model)
        │   create Professional rows, link categories
        ▼
 4. publish ────────── businesses with a result → status "listed"
        │
        ▼
 Public API: /api/studios/nearby/, /api/artists/nearby/, ...
```

Every step writes a `DiscoveryRunLog` row per business, and every business gets
a `DiscoveryRunResult`. Open a run in the Django admin to see what happened to
each business and why.

The details of each step, and the reasons behind them, are in
[docs/pipeline.md](docs/pipeline.md). The API is described in
[docs/api.md](docs/api.md). To add your own trade, read
[docs/new-vertical.md](docs/new-vertical.md).

## Project layout

| Path | What it contains |
| --- | --- |
| [`app/verticals/`](app/verticals/) | One file per trade: map query, keywords, team page patterns, prompt notes, categories |
| [`app/maps/`](app/maps/) | `MapsProvider` interface, the Google Maps provider and a demo provider |
| [`app/scraping/`](app/scraping/) | Fetching pages (with robots.txt check and fallbacks), HTML to text, finding the team page |
| [`app/discovery/`](app/discovery/) | `DiscoveryRun` models, the four pipeline steps, the language model extraction, the Celery task |
| [`app/directory/`](app/directory/) | `Business`, `Professional`, `Category`, `Place` models and the public API |
| [`app/config/`](app/config/) | Django settings, URLs and the Celery app |

## Quick start with the demo (no API keys)

Requirements: Python 3.13 or newer, [uv](https://docs.astral.sh/uv/), Docker,
and the GDAL and GEOS libraries for GeoDjango (`brew install gdal geos` on
macOS, `apt install gdal-bin` on Debian and Ubuntu).

```sh
cp .env.example .env            # the defaults use the demo providers
docker compose up -d db          # PostGIS on port 5433
uv sync
uv run python app/manage.py migrate
uv run python app/manage.py load_vertical tattoo
uv run python app/manage.py loaddata places_austria
uv run python app/manage.py run_discovery tattoo "Salzburg, Austria"
uv run python app/manage.py runserver
```

To use the language model in the demo as well, set `EXTRACTION_MODEL` to a
model name and add the matching key (see below). With `EXTRACTION_MODEL=demo`
the extraction step returns recorded answers for the demo websites.

The run prints what happened to each business:

```
  Inkwell Tattoo Collective: With professionals
  Black Pine Tattoo: With professionals
  Silver Ring Piercing: Website does not match the vertical
```

"Silver Ring Piercing" shows a common case: the map provider returns a piercing
studio for "tattoo studio", and the keyword check removes it. "Studio Without
Website" is found on the map but stops at step 2.

Then open:

- http://localhost:8000/api/docs/ for the interactive API documentation
- http://localhost:8000/api/artists/nearby/?lat=47.8&long=13.045&radius=5&styles=blackwork
- http://localhost:8000/admin/ for the runs and their logs (create a user with
  `uv run python app/manage.py createsuperuser`)

The same works for dentists:

```sh
uv run python app/manage.py load_vertical dentist
uv run python app/manage.py run_discovery dentist "Salzburg, Austria"
```

With Docker only, `docker compose up` starts the database, Redis, the web
server and a Celery worker. The commands above then run inside the container,
for example `docker compose exec web python app/manage.py load_vertical tattoo`.

## Using real providers

Set these in `.env`. The file is in `.gitignore`. Do not commit it.

| Setting | Value | Needed for |
| --- | --- | --- |
| `MAPS_PROVIDER` | `google` | real businesses |
| `GOOGLE_MAPS_KEY` | a key with the Places API enabled | `MAPS_PROVIDER=google` |
| `EXTRACTION_MODEL` | for example `openai:gpt-5.1` or `anthropic:claude-sonnet-4-5` | real extraction |
| `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` | the key of the model provider | real extraction |
| `SCRAPING_PROVIDER` | `none`, `zyte` or `playwright` | websites that refuse a plain request |
| `ZYTE_API_KEY` | a [Zyte API](https://www.zyte.com/zyte-api/) key | `SCRAPING_PROVIDER=zyte` |

`EXTRACTION_MODEL` takes any model name that
[pydantic-ai](https://ai.pydantic.dev/models/overview/) understands.

For `zyte` or `playwright`, install the extra: `uv sync --extra zyte` or
`uv sync --extra playwright && uv run playwright install chromium`.

Each run costs money with real providers: one map search (up to 3 pages), one
details request per new business, and one model call per business with a
website. Start with a small place.

### Running in the background

With `CELERY_TASK_ALWAYS_EAGER=True` (the default) a run executes inside the
command or the admin request that started it. For real runs, which take
minutes, set it to `False`, start Redis (`docker compose up -d redis`, port
6380, so set `CELERY_BROKER_URL=redis://localhost:6380/0`) and a worker:

```sh
uv run celery --workdir app -A config worker --pool=threads -l info
```

Then create runs in the admin and start them with the "Start the selected
pending runs" action, or use `run_discovery`. Only one run can be running at a
time.

## Be respectful when you scrape

The fetcher sends a user agent that names this project (`SCRAPER_USER_AGENT`)
and follows `robots.txt` (`RESPECT_ROBOTS_TXT`). Only the home page and one
team page are fetched per business. Data about people is personal data: check
the law that applies to you (in the EU, the GDPR) before you store or publish
it, and give businesses a way to be removed. The admin action "Remove and never
discover again" sets a business to `opted_out`, and later runs skip it.

The map provider's terms decide what you may store from its responses. This
project stores the provider's place id, plus the website and phone number that
the business published itself.

## Tests and checks

The tests need the PostGIS database from `docker compose up -d db`. They make no
network requests.

```sh
uv run pytest
uv run ruff check app
uv run ruff format --check app
```

## License

[MIT](LICENSE)
