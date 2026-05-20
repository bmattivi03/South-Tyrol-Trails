# South Tyrol Trails

A hiking and cycling route explorer for South Tyrol, built on data from the
[Open Data Hub](https://opendatahub.com).

The app lets you browse, filter and visualize trails on a map, see nearby
points of interest (gastronomy, parks, castles, churches, water points,
accommodations), check weather conditions, and plan A\* routes on the
hiking trail network.

## Stack

- **Backend** — FastAPI (Python 3.11), SQLAlchemy 2, PostGIS, Redis, ARQ
- **Frontend** — Next.js 15, React 19, TypeScript, Mapbox GL JS, Zustand, Tailwind
- **Infra** — Docker Compose (postgres, redis, backend, worker, frontend)
- **Data source** — [tourism.api.opendatahub.com](https://tourism.api.opendatahub.com) (public, no auth)

## Architecture

```
ODH Content API
    │
    ▼  ingestion (one-off seed from legacy JSON snapshots)
PostgreSQL + PostGIS
    ├── activity      (hiking + cycling routes, SRID 4326)
    ├── poi           (6 categories)
    └── activity_poi  (spatial join)
    │
    ▼  FastAPI (port 8001)
    /v1/activities, /v1/pois, /v1/weather, /v1/routing/plan, /v1/health
    │
    ▼  Next.js (port 3001)
    Mapbox map + sidebar + detail panel + routing panel
```

## Getting started

### Prerequisites

- Docker + Docker Compose
- A free [Mapbox token](https://account.mapbox.com/) for the frontend

### 1. Configure environment

```bash
cp .env.example .env

# frontend env (not tracked) — create frontend/.env.local with:
#   NEXT_PUBLIC_MAPBOX_TOKEN=pk.your_token_here
#   NEXT_PUBLIC_API_BASE_URL=http://localhost:8001
```

### 2. Start the stack

```bash
docker compose up --build
```

Services come up on:
- Frontend → http://localhost:3001
- Backend  → http://localhost:8001 (Swagger at `/docs`)
- Postgres → localhost:5433
- Redis    → localhost:6380

### 3. Initialize the database

```bash
# apply migrations
docker exec south-tyrol-trails-backend-1 alembic upgrade head

# seed activities + POIs from legacy snapshots (requires the data files —
# see "Re-generating seed data" below)
docker exec south-tyrol-trails-backend-1 python -m app.services.ingestion.seed_from_legacy

# spatially match POIs to cycling routes
docker exec south-tyrol-trails-backend-1 python -m app.services.ingestion.match_cycling_pois

# restart backend so the routing graph rebuilds from the seeded DB
docker restart south-tyrol-trails-backend-1
```

> **Note**: this repository excludes the large legacy JSON snapshots
> (~280 MB). To regenerate them, run the legacy pipeline scripts below.

## API endpoints

| Endpoint | Notes |
|---|---|
| `GET  /v1/activities` | `?kind=hiking\|cycling &limit &city &minLength &maxLength` |
| `GET  /v1/activities/map-geojson` | GeoJSON FeatureCollection (simplified), used as a Mapbox source URL |
| `GET  /v1/activities/{id}/geometry` | `?precision=simplified\|full` |
| `GET  /v1/activities/{id}/pois` | POIs matched to this activity |
| `GET  /v1/pois` | `?kind= &activityId=` |
| `GET  /v1/weather` | `?lat= &lon=` (proxied from ODH) |
| `POST /v1/routing/plan` | `{start:{lat,lon}, end:{lat,lon}, profile:"hiking"}` — A\* + Redis cache |
| `GET  /v1/health` | DB + Redis + graph status |

## Repository layout

```
backend/                  FastAPI app, SQLAlchemy models, Alembic migrations
  app/api/                REST endpoints
  app/db/                 models, session, migrations
  app/services/ingestion  legacy → DB seeding and POI matching
  app/services/routing    in-memory graph + A* on hiking trails
  app/workers/            ARQ worker tasks

frontend/                 Next.js 15 app
  src/components/Map/     MapView, RouteLayer, POILayer, RoutePathLayer
  src/components/Sidebar/ explore + filters + routing UI
  src/components/DetailPanel/  selected-route detail
  src/store/appStore.ts   single Zustand store (all UI + data state)
  src/lib/apiClient.ts    typed fetch wrappers
  src/i18n/               hand-rolled translations (it/en/de)

legacy/                   one-off pipeline scripts that produced the seed data
                          (see legacy/01-get-the-data/ and legacy/02-enrich-the-data/)

docker-compose.yml        full local stack
```

## Re-generating seed data

The legacy pipeline fetches the raw data from the ODH Tourism API and
enriches hiking routes with nearby POIs. Run sequentially:

```bash
python3 legacy/01-get-the-data/get_data.py
python3 legacy/02-enrich-the-data/scripts/filter_major_cities_30km_min3km.py
python3 legacy/02-enrich-the-data/scripts/match_enrichment.py
python3 legacy/02-enrich-the-data/scripts/fetch_cycling.py
```

POI distance thresholds: gastronomy 800 m, churches / water points 300 m,
parks / castles / accommodations 500 m.

## Development notes

- The routing graph is **hiking-only** by design; it is built once at
  backend startup from `activity.kind='hiking'`.
- `activity.geom` is `geometry(Geometry, 4326)` (not `LineString`),
  because cycling routes are often `MultiLineString`. Code that iterates
  geometries must branch on `geom.type`.
- `ST_StartPoint` returns NULL on `MultiLineString`, so `start_lat` /
  `start_lon` can be null for some cycling activities.
- After re-seeding, **restart the backend** to rebuild the routing graph,
  and flush Redis (or wait for TTL) to drop stale route caches.

## License

Data © Open Data Hub. Code MIT.
