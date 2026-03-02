# Architecture Overview

> **Phase A complete** (2026-02-28): schema migrations, seed ingestion (69 buildings / 934 rooms), tile-based navigation graph (3 068 nodes / 3 247 edges), graph validator, dataset export prototype.
>
> **Map Pipeline v2** (2026-02-28): standardized map authoring, source-agnostic import/export pipeline with canonical contract (MapBundle v1), custom + hustmap adapters, staged full-rebuild activation, PMTiles packaging, PostGIS foundation, attribution gates.
>
> **Phase E substantially complete** (2026-03-01): public read-only API endpoints for entities, map overlays, search, nearest-node, route, and dataset manifest; Dijkstra routing with segment split; bilingual search service; private `/sync/*` API for kiosk packages; 199 backend tests passing.

## Components

- Android kiosk app (offline runtime, fixed origin)
- Public web app (internet-facing, read-only)
- Backend services (FastAPI)
- PostgreSQL + PostGIS (authoritative source with geospatial support)
- Directus (self-hosted admin operations panel on existing PostgreSQL)
- QGIS + PostGIS for spatial data editing
- Self-hosted reverse proxy/cache for public static and cacheable map assets
- Full extracted map baseline from `data/hustmap/raw/latest`
- All extracted building entities from baseline snapshot (`69` buildings currently)
- Two-layer map model: campus layer + building floor layer
- **Map ingest adapter framework** (custom GeoJSON + hustmap adapters)
- **Canonical MapBundle v1 contract** with JSON Schema validation

## Network Planes

Private plane (LAN/VPN):

- Directus admin panel
- QGIS → PostGIS spatial editing
- Admin/write API
- Dataset export and kiosk sync endpoints
- Database

Public plane (internet):

- Public web frontend
- Public read-only API endpoints

Current testing stage:

- Local-only self-hosting (LAN/localhost); internet exposure is postponed.

## Data Flow

1. Admin edits spatial data (nodes, edges, geometries) in QGIS connected to PostGIS.
2. Admin edits metadata (bilingual labels, settings) in Directus.
3. Admin triggers import/validation and publishes dataset via Directus.
4. Kiosk checks manifest at startup and every 6 hours, then atomically updates on version mismatch.
5. Public web consumes read-only API for search/map/route preview.

## Map Pipeline (v2 — Source-Agnostic)

The map pipeline is now source-agnostic with a canonical contract layer:

### Canonical Contract (MapBundle v1)

Source data must conform to `data/contracts/mapbundle-v1/` JSON Schemas:

- `manifest.json` — bundle metadata and version
- `buildings.geojson` — GeoJSON FeatureCollection of buildings
- `rooms.geojson` — rooms with building_id + level references
- `facilities.geojson` — parkings, gates, ATMs, etc.
- `pathways.geojson` — walkable path LineStrings
- `entrances.geojson` — building entrance Points
- `floors.json` — floor metadata table
- `attribution.json` — source attribution (required for publish)

### Adapter Framework

Source adapters convert provider-specific data → StagingData → canonical DB tables:

- **CustomGeoJSONAdapter**: reads MapBundle v1 directory directly
- **HustmapAdapter**: converts hustmap raw snapshot → MapBundle v1 staging

### Import Pipeline

1. Adapter loads source → `StagingData`
2. Validate staging (schema, referential integrity, floor coverage, attribution)
3. Transactional full rebuild: clear canonical tables → bulk insert from staging
4. On failure: rollback — previous data remains intact

### Pipeline Commands

```bash
make map-validate-source BUNDLE=<path>       # Validate a MapBundle directory
make map-import-custom BUNDLE=<path>          # Import custom MapBundle
make map-import-hustmap SNAPSHOT=<path>       # Import hustmap snapshot
make map-build BUNDLE=<path> VERSION=<tag>    # Full pipeline: import → graph → validate → package → dataset
make map-package VERSION=<tag>                # PMTiles packaging to data/maps/<version>/
```

## Map Construction (PoC)

1. Ingest raw baseline from `data/hustmap/raw/latest` (buildings, rooms, styles, sprites, tiles).
2. Build canonical entities in backend storage (`buildings`, `floors`, `rooms`, `nodes`, `edges`).
3. Build floor catalog from source floor metadata (building detail `total_floor` + room `floor_num`) and include all discovered floors.
4. **Build navigation graph** from hustmap's own `.pbf` vector tiles (zoom 16):
   - Parse `lines` layer features (footway, service, steps, path, secondary, primary …) per tile.
   - Convert tile-local pixel coordinates to WGS-84 using the standard tile-to-lonlat formula.
   - Merge near-identical endpoints across tile boundaries (5 m tolerance).
   - Bridge remaining gaps across disconnected road segments (50 m tolerance).
   - Snap building entrances, parking, and kiosk node to the nearest outdoor path node.
   - Add indoor star topology per building (entrance → vertical transit → floor hallways → room nodes).
   - Highway weight multipliers bias routing away from busy roads toward footways/paths.
5. Package map assets into three layers:
   - Basemap layer: Protomaps OSM extract PMTiles (z0–15) for world/street context.
   - Campus layer: hustmap campus PMTiles (z16–18) with campus-specific style layers.
   - Floor layer: per-building/per-floor GeoJSON from API and metadata.
6. Export dataset bundle with manifest/checksum for kiosk activation.
7. Render route overlays on campus layer, then on selected floor layer for indoor segments.

### Graph Coordinate System

All outdoor graph nodes use **WGS-84 (lon, lat)** from the hustmap tile data.
Indoor (hallway/room) nodes inherit the building’s centroid coordinate with small synthetic offsets.
Edge weights are **haversine distances in metres** multiplied by highway-type factor.

## Proposed Tech Stack (PoC)

- Android kiosk: `Kotlin` + `Jetpack Compose` + `Room (SQLite)` + `Coroutines/Flow` + `MapLibre Native Android`.
- Backend services: `Python 3.12` + `FastAPI` + `Pydantic v2` + `SQLAlchemy 2` + `Alembic` + `psycopg`.
- Public web: `TypeScript` + `React` + `Vite` + `MapLibre GL JS` + `TanStack Query` + `React Router` + `Bun` (package manager/runtime).
- Admin panel: `Directus` (self-hosted, Docker) on existing PostgreSQL schema; no custom frontend code.
- Spatial editing: `QGIS` connected to `PostGIS`.
- Database/search: `PostgreSQL 18` + `PostGIS 3.6` + `pg_trgm` for geospatial + similarity search.
- Edge/infrastructure: `Nginx` reverse proxy/cache + `Docker Compose` for local self-hosted environments.
- Data tooling: `uv` for Python environment/tooling + repository `scripts/` for snapshot ingest, map import, and dataset packaging.
- Map packaging: `PMTiles` format for both basemap and campus layers; floor detail via API GeoJSON.
- Testing: `pytest`/`httpx` (backend), `JUnit` (Android), `Vitest` + `Playwright` (web).

## Boundary Rules

- Kiosk runtime must keep functioning without internet.
- Public API cannot mutate data.
- Admin/write endpoints stay private and authenticated.
- Runtime localization uses curated bilingual strings only (no auto-translation fallback).
