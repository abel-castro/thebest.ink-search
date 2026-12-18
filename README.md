# thebest.ink-search

This Django project builds a searchable directory of local businesses and
the people who work there.

**Which tattoo artists do blackwork within 5 km of central Salzburg?**
To answer that question, the app finds studios on Google Maps. A language
model reads their websites to identify each artist, their contact details
and their styles. The app stores the results in PostGIS and makes them
searchable through a read-only API.

## Choose a business type

To build a directory, choose a **business type** and a **place**. Each
business type defines what to search for, how to find the team page and
which people to include.

| Business type | Map search | People to include | Example specialty |
| --- | --- | --- | --- |
| [`tattoo`](app/business_types/tattoo.py) | tattoo studio in Salzburg, Austria | Resident tattoo artists | Blackwork |
| [`dentist`](app/business_types/dentist.py) | dentist in Salzburg, Austria | Dentists and orthodontists | Orthodontics |

The code calls each specialty a `Category`. Run `load_business_type tattoo`
to load tattoo styles. Then `run_discovery` finds studios and matches artists
to those styles.

To support another business type, follow the [guide to adding nail studios](docs/new-business-type.md).

## Run the demo without API keys

The demo uses fictional businesses, sample websites and recorded model
responses. The demo map returns Salzburg examples for any city.

### 1. Configure the demo

From the project root, copy [`.env.example`](.env.example) to `.env` if needed.

```sh
cp -n .env.example .env
```

The example file selects an OpenAI model. **Set `EXTRACTION_MODEL=demo`**
in `.env` and check that all three providers use the demo.

```dotenv
MAPS_PROVIDER=demo
SCRAPING_PROVIDER=demo
EXTRACTION_MODEL=demo
```

### 2. Find tattoo studios

You'll need Docker with Compose. Choose one of the following setups.

<details>
<summary>Run everything in Docker</summary>

Run `docker compose up` to start PostGIS, Redis, Django and a Celery worker.
Once Django is serving requests, run these commands in a second terminal.

```sh
docker compose exec web python app/manage.py load_business_type tattoo
docker compose exec web python app/manage.py loaddata places_austria
docker compose exec web python app/manage.py run_discovery tattoo "Salzburg, Austria"
```

Watch the first terminal for the worker's completion message. For other
`manage.py` commands, replace `uv run` with `docker compose exec web`.

</details>

<details open>
<summary>Run Django locally with PostGIS in Docker</summary>

Install Python 3.13 or newer, [uv](https://docs.astral.sh/uv/), GDAL and GEOS.

- **macOS** — Run `brew install gdal geos`. If Django can't find the libraries,
  check and uncomment `GDAL_LIBRARY_PATH` and `GEOS_LIBRARY_PATH` in `.env`.
- **Debian or Ubuntu** — Run `apt install gdal-bin`.

```sh
docker compose up -d db
uv sync
uv run python app/manage.py migrate
uv run python app/manage.py load_business_type tattoo
uv run python app/manage.py loaddata places_austria
uv run python app/manage.py run_discovery tattoo "Salzburg, Austria"
uv run python app/manage.py runserver
```

</details>

### 3. Check the results

On a fresh database, the demo finds four businesses and lists **two studios
and three artists**. Silver Ring Piercing has no tattoo keywords on its home
page. Studio Without Website has no site to read. Both stay out of search.

Connection errors for `.example` addresses are expected. The app tries each
URL before loading the local copy.

[Search for blackwork artists within 5 km of central Salzburg](http://localhost:8000/api/artists/nearby/?lat=47.8&long=13.045&radius=5&business_type=tattoo&styles=blackwork).
You should get **one match**. Remove `&styles=blackwork` to see all three artists.

The API uses the original tattoo directory's names. `/api/artists/` lists
professionals of any business type. Use `business_type=tattoo` to see only
tattoo artists and `styles=blackwork` to narrow the results by specialty.

Try other searches in the [interactive API docs](http://localhost:8000/api/docs/)
or see the [API reference](docs/api.md) for all endpoints and filters.

## How a discovery run works

1. **Find new businesses.** The app skips map results with a provider ID
   already in the database. Repeat runs won't refresh existing listings.
2. **Get contact details.** The map provider supplies the website, phone
   number and country. Only businesses with a website continue.
3. **Identify the team.** If the home page contains a relevant keyword, the
   app looks for a team page and sends the available text to the model.
   It saves each person with a name and at least one way to reach them
   (email, phone or Instagram).
4. **Publish the results.** After successful extraction, the API lists the
   business even if the model found no individual profiles.

To see why a business was skipped, create an admin account with
`uv run python app/manage.py createsuperuser` and open the run in
[Django admin](http://localhost:8000/admin/). The [pipeline guide](docs/pipeline.md)
explains each step, the model prompt and how failures are handled.

## Use real businesses and websites

Update `.env` with the settings below, then restart Django and any workers.
Keep API keys out of Git.

| Setting | What to use |
| --- | --- |
| `MAPS_PROVIDER` | `google` |
| `GOOGLE_MAPS_KEY` | A Google Maps key with the Places API enabled |
| `SCRAPING_PROVIDER` | `none` for plain HTTP, or `zyte` or `playwright` as a fallback |
| `EXTRACTION_MODEL` | A [Pydantic AI model](https://ai.pydantic.dev/models/overview/) such as `openai:gpt-5.1` or `anthropic:claude-sonnet-4-5` |
| `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` | The key for your chosen model |

To try a live model on the fictional websites, change only the model and
its API key before your first demo run.

For Zyte, set `ZYTE_API_KEY` and run `uv sync --extra zyte`. For Playwright,
run `uv sync --extra playwright && uv run playwright install chromium`.

Start with a small area to limit costs. A run can request several pages of
map results, look up details for each new business and send each relevant
website's text to the model.

### Find tattoo artists in Neumarkt am Wallersee

With Google Maps and a live model configured, run the following commands
in a second terminal while Django is running.

```sh
uv run python app/manage.py load_business_type tattoo
uv run python app/manage.py run_discovery tattoo "Neumarkt am Wallersee, Austria"
```

Once the run finishes, [search for tattoo artists within 5 km of Neumarkt am Wallersee](http://localhost:8000/api/artists/nearby/?lat=47.9453&long=13.2247&radius=5&business_type=tattoo).
You should see **Simone Benedikt** among the results. Live results depend
on which studios Google Maps returns and what their websites list.

### Run searches in the background

The Docker setup already includes a Celery worker. To run discovery in the
background with local Python, set these values in `.env` and restart Django.

```dotenv
CELERY_TASK_ALWAYS_EAGER=False
CELERY_BROKER_URL=redis://localhost:6380/0
```

Start Redis and the worker in a separate terminal.

```sh
docker compose up -d redis
uv run celery --workdir app -A config worker --pool=threads -l info
```

Use `run_discovery` or choose **Start the selected pending runs** in Django
admin. Only one discovery run can be active at a time.

### Respect websites and removal requests

The fetcher checks `robots.txt` by default and reads the home page and at
most one team page. Set `SCRAPER_USER_AGENT` to identify your project.

Before storing or publishing real data, check the map provider's terms and
the privacy rules that apply to you. Give businesses a way to request removal.
In Django admin, **Remove and never discover again (opted out)** hides the
business and its people from the API and keeps later runs from adding it back.

## Where to find the code

| Directory | What it does |
| --- | --- |
| [`app/business_types/`](app/business_types/) | Defines the search terms, website checks, model instructions and specialties for each business type |
| [`app/maps/`](app/maps/) | Searches Google Maps or the demo data |
| [`app/scraping/`](app/scraping/) | Fetches pages, finds team links and converts HTML to text |
| [`app/discovery/`](app/discovery/) | Runs the four steps, calls the model and records results |
| [`app/directory/`](app/directory/) | Defines the directory models and serves the API |
| [`app/config/`](app/config/) | Configures Django, URLs and Celery |

## Tests and checks

The tests use PostGIS and make no requests to external services.

```sh
docker compose up -d db
uv run pytest
uv run ruff check app
uv run ruff format --check app
```

## Project history

[TheBest.Ink](https://thebest.ink) built this software for its public tattoo
artist directory. When the product shifted to tools for artists and studios,
the discovery and search code became open source.

This version supports multiple business types, stores descriptions in English
and includes fictional demo data. Accounts, profile claims, bookings, reviews
and ranking stayed in the original product.

## License

[MIT](LICENSE)
