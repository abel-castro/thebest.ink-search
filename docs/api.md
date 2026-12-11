# Public API

All endpoints are read-only and need no login. They show `listed` businesses
and `listed` professionals of `listed` businesses only.

The OpenAPI schema is at `/api/schema/`, and an interactive page to try the
endpoints is at `/api/docs/`.

## Path names

The paths keep the names they had in thebest.ink, because tattoo studios are
the main example. Each path serves the generic model for every trade:

| Path | Model | Example for dentists |
| --- | --- | --- |
| `/api/studios/` | `Business` | a dental practice |
| `/api/artists/` | `Professional` | a dentist |
| `/api/styles/` | `Category` | orthodontics |
| `/api/places/search/` | `Place` | a town |

Use `?vertical=dentist` to get only dentists.

## Lists and pagination

List endpoints return pages:

```json
{"count": 3, "next": null, "previous": null, "results": [...]}
```

Use `?limit=` (at most 100, default 20) and `?offset=` to move through the
pages.

## Filters

All business and professional endpoints accept these optional filters:

| Parameter | Example | Meaning |
| --- | --- | --- |
| `vertical` | `tattoo` | only this trade |
| `country_code` | `AT` | ISO 3166-1 alpha-2 code of the business |
| `styles` | `blackwork,realism` | people with at least one of these category slugs |

## Endpoints

### `GET /api/studios/`

Listed businesses, sorted by name, each with its listed professionals.

### `GET /api/studios/{slug}/`

One business.

### `GET /api/studios/nearby/?lat=&long=&radius=`

Businesses within `radius` kilometres of the point, nearest first. Each result
has `distance_km`. `radius` is optional (default 30, from 1 to 300).

```sh
curl "http://localhost:8000/api/studios/nearby/?lat=47.8&long=13.045&radius=5&vertical=tattoo"
```

### `GET /api/artists/`

Listed professionals, each with a short summary of their business.

### `GET /api/artists/{slug}/`

One professional.

### `GET /api/artists/nearby/?lat=&long=&radius=`

Professionals whose business is within `radius` kilometres, nearest first.

```sh
curl "http://localhost:8000/api/artists/nearby/?lat=47.8&long=13.045&radius=10&styles=blackwork"
```

```json
{
  "count": 1,
  "results": [
    {
      "first_name": "Jonas",
      "last_name": "Feldner",
      "slug": "jonas-feldner-inkwell-tattoo-collective",
      "about": "Jonas has tattooed since 2015 and works in bold blackwork and geometric designs.",
      "instagram": "https://instagram.com/jonas.black.demo/",
      "active_since": 2015,
      "categories": [{"name": "Blackwork", "slug": "blackwork", "vertical": "tattoo", "description": "..."}],
      "business": {"name": "Inkwell Tattoo Collective", "slug": "inkwell-tattoo-collective", "location": {"lat": 47.8027, "long": 13.0485}, "...": "..."},
      "distance_km": 0.4
    }
  ]
}
```

### `GET /api/styles/?vertical=`

All categories, for example all tattoo styles. Not paginated.

### `GET /api/places/search/?q=&limit=`

Places whose name contains `q`, featured places first. A client uses this to
turn what the user types ("salz") into coordinates for the nearby endpoints.
The `places_austria` fixture contains about 150 Austrian towns.

### Health checks

- `GET /live/` answers when the Django process runs.
- `GET /ready/` answers 200 when the database can be reached, and 503 when not.

## Errors

Invalid parameters return 400 with the field name and a message:

```json
{"radius": ["The radius must be between 1 and 300 km."]}
```
