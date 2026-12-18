# The discovery pipeline, step by step

The code is in [`app/discovery/pipeline.py`](../app/discovery/pipeline.py). A
run is started by `DiscoveryRun.start()`, which queues
`discovery_run_task` in [`app/discovery/tasks.py`](../app/discovery/tasks.py).
The task builds the three outside services and calls `run_pipeline`:

| Service | Interface | Implementations |
| --- | --- | --- |
| Map provider | `maps.interface.MapsProvider` | `GoogleMapsProvider`, `DemoMapsProvider` |
| Page fetcher | `scraping.fetch.PageFetcher` | plain HTTP, with `ZyteScrapingProvider`, `PlaywrightScrapingProvider` or `DemoScrapingProvider` as fallback |
| Extractor | `discovery.extraction.Extractor` | `LLMExtractor`, `DemoExtractor` |

The pipeline gets them as one `PipelineServices` object. Tests pass fake
services the same way, so no test needs a network connection.

## Visibility of a business

Every `Business` and `Professional` has a `visibility_status`:

| Status | Meaning | Shown by the API |
| --- | --- | --- |
| `discovered` | found by the pipeline, not finished yet | no |
| `listed` | the pipeline read its website | yes |
| `rejected` | the website did not look like this trade | no |
| `opted_out` | the business asked to be removed | no |

A business stays `discovered` when a step fails, for example when the map
provider has no website for it. An admin can still list it by hand. A later run
does not create it again, because its map provider id is already stored.

A `rejected` or `opted_out` business is never changed by a later run.

## Step 1: find businesses

`find_businesses` sends `business_type.query_for(place)`, for example "tattoo studio
in Salzburg, Austria", to the map provider. The Google provider uses the Places
API "Text Search", which returns up to 20 results per page and up to 3 pages.

For each result with an id and coordinates, a `Business` is created unless a
business with the same provider id exists. The country code is read from the
last part of the address ("..., Austria" gives "AT").

Only new businesses continue to the next steps. This keeps the cost of a second
run for the same place close to one search request.

## Step 2: fetch details

`fetch_details` asks the map provider for the website, the phone number and the
country of each new business. The Google provider asks for three fields only,
because each field group has its own price.

A business without a website cannot go through step 3 and stays `discovered`.

## Step 3: extract professionals

`extract_professionals` handles each business with a website:

1. **Social media check.** Many small businesses give an Instagram or Facebook
   page as their website. These pages need a login to show their content, so the
   business is marked as failed.
2. **Fetch the home page.** `PageFetcher` checks `robots.txt`, then sends a
   plain HTTP request. If that fails or returns something other than 200, it
   asks the fallback provider. Zyte first asks for the plain HTML, which is
   cheaper, and asks for a browser render only when the HTML is short or asks for
   JavaScript.
3. **HTML to text.** `html2text` turns the page into short Markdown-like text.
   Links stay in the text, because Instagram links of the people are often only
   in an `href`. Images are dropped.
4. **Bot protection check.** A page that says "verifying you are human" is not
   the website, so the business is marked as failed.
5. **Keyword check.** The text must contain one of
   `business_type.relevance_keywords`. A text search for "tattoo studio" also returns
   piercing studios, barbers and shops. These are set to `rejected`, so no
   model call is spent on them now or in a later run.
6. **Team page.** Home pages often show only the business. `find_team_page_url`
   looks for a link on the same site whose text or address matches
   `business_type.team_page_patterns` ("team", "artists", "Künstler", ...). Its text
   is added to the home page text.
7. **Extraction.** The extractor gets the website text, the business type
   and its category names. `LLMExtractor` builds the prompt with
   `build_prompt` and asks the model for a `BusinessData` object. pydantic-ai
   checks the answer against the pydantic model and asks again when it does not
   fit, so the pipeline always receives typed data.
8. **Store.** The business gets its description and email. A professional is
   created for each person with a name and at least one way to contact them
   (email, Instagram or phone), unless the business already has a person with
   that name. The pipeline matches category names from the model to
   `Category` rows for the same business type. Invalid email addresses are dropped.

The result of each business is stored as a `DiscoveryRunResult`.

## Step 4: publish

`publish` sets every business with the result "with professionals" or "without
professionals" to `listed`, together with its professionals. A business without
professionals is listed as well: the business itself is still useful in the
search.

## The prompt

The prompt has three parts:

- a system prompt that says to extract only what the text states;
- the rules for the business and for each person, the same for every trade;
- the trade-specific notes from `business_type.extraction_notes`. For tattoo studios
  these say to leave out guest artists, because a guest works at the studio for
  a few days only. For dental practices they say to leave out assistants and
  reception staff.

The model also gets the list of categories of the trade, and is told to use
only names from that list. This keeps the categories in the database clean,
instead of a new spelling of "black and grey" for each website.

## Errors

- An error in one business (for example a model error) marks only that
  business as failed. The run continues with the next business.
- An error outside the loop (for example a missing API key) marks the whole run
  as failed and stores the message in `DiscoveryRun.error_message`.
- Only one run can be running at a time. `DiscoveryRun.start()` locks the row
  and refuses to start while another run is running, because two runs for the
  same place would pay twice for the same requests.
