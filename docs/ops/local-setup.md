# Local Setup and Build

## Prerequisites

- `uv` (Python environment and dependency manager)
- `Python 3.12+`
- `bun` (for `web-app`)
- `docker` + `docker compose` (for the dev PostgreSQL instance and Directus)
- `make`
- `QGIS` (optional, for spatial data editing via PostGIS)

## Bootstrap

From repo root:

```bash
make setup
```

This will:

- create `.venv`
- install Python dependencies
- install Bun dependencies in `web-app`

## Environment Variables

Copy `.env` (already present) and adjust if needed:

```bash
cat .env           # review DATABASE_URL, ADMIN_JWT_SECRET, CORS_ORIGINS
```

Default database URL: `postgresql+psycopg://hustnav:hustnav@localhost:5432/hustnav`

## Start Dev Database

```bash
make db-up         # start PostgreSQL 18 + PostGIS 3.6 container on localhost:5432
make db-migrate    # apply Alembic migrations (creates all tables + geometry columns)
```

If you previously ran PostgreSQL 17 or older images, run a clean reset once.
PostgreSQL 18 images use a different data directory mount path (`/var/lib/postgresql`):

```bash
make db-reset
```

Rollback one migration:

```bash
make db-downgrade
```

Full reset (drop + recreate):

```bash
make db-reset
```

## Map Pipeline v2 (Recommended)

The v2 pipeline uses canonical MapBundle contracts, an adapter framework, and
PostGIS geometry columns. Use this for new imports.

### Validate a MapBundle source directory

```bash
make map-validate-source BUNDLE=path/to/mapbundle
# Runs 6 checks: required files, schema, referential integrity, floors, labels, attribution
```

### Import from a custom GeoJSON MapBundle

```bash
make map-import-custom BUNDLE=path/to/mapbundle
# Full-rebuild: clears existing data, loads new bundle transactionally
```

### Import from a hustmap raw snapshot

```bash
make map-import-hustmap SNAPSHOT=data/hustmap/raw/latest
# Converts hustmap snapshot → StagingData → DB (full rebuild)
```

### Build the standardized v2 dataset

```bash
make map-build VERSION=custom-v1 BUNDLE=path/to/mapbundle
# Runs: import -> graph-generate -> graph-validate -> floor-placeholders ->
#       map-sync-assets -> map-package -> dataset-build -> kiosk-package -> floor-assets-qa
# Outputs:
#   data/maps/custom-v1/campus.pmtiles
#   data/maps/custom-v1/artifacts.json
#   data/datasets/custom-v1/manifest.json (includes source + artifacts metadata)
```

Sync self-hosted Protomaps fonts/sprites for map label/icon rendering:

```bash
make map-sync-assets
```

### Publish and rollback

```bash
make map-publish VERSION=poc-v2   # validate + atomic symlink swap → current
make map-rollback                 # restore current from last-known-good
```

Build kiosk delivery package (ZIP + SQLite + assets):

```bash
make kiosk-package VERSION=poc-v2
```

Generate placeholder floor assets and backfill floor overlay metadata:

```bash
make floor-placeholders
```

Validate floor asset coverage in a built dataset:

```bash
make floor-assets-qa DATASET=data/datasets/poc-v2
```

### Graph with config file

```bash
PYTHONPATH=. uv run python scripts/generate_nav_graph.py \
  --config path/to/graph-config.json
```

CLI args override config file values, which override defaults.

---

## Phase A Data Pipeline (Legacy — Still Functional)

Run the full pipeline in order:

```bash
# 1 — Ingest seed data from data/hustmap/raw/latest
make seed-ingest
# Result: 69 buildings, 151 floors, 934 rooms, 16 facilities in DB

# 2 — Generate navigation graph from hustmap vector tiles
make graph-generate
# Result: 3 068 nodes, 3 247 edges; 0 snap failures

# 3 — Validate graph structure (8 checks)
make graph-validate

# 4 — Export versioned dataset bundle
make dataset-build
# Output: data/datasets/<UTC-timestamp>/

# Run all four steps in one command:
make phase-a
```

Build a named dataset version:

```bash
PYTHONPATH=. uv run python scripts/build_dataset.py --version poc-v1
```

Regenerate graph only with custom tile dir or snap radius:

```bash
PYTHONPATH=. uv run python scripts/generate_nav_graph.py \
  --tile-dir data/hustmap/raw/latest/map/tiles/map26maptiler \
  --zoom 16 \
  --snap-radius 100
```

## Run Services

Backend (FastAPI dev server):

```bash
make backend-run
```

Public web app:

```bash
cd web-app
bun run dev
```

Admin panel (Directus):

```bash
make directus-up
# Access at http://localhost:8055 (or http://admin.hustnav.local via nginx)
# Default login: admin@hustnav.local / hustnav-admin
```

Spatial editing (QGIS):

- Open QGIS and add a PostGIS connection:
  - Host: `localhost`, Port: `5432`, Database: `hustnav`
  - User: `hustnav`, Password: `hustnav`
- Load tables: `nodes`, `edges`, `buildings`, `facilities` as vector layers
- Edit geometries, save directly to PostGIS
- After editing, trigger import/validation/publish via Directus panel

## Validation Before Push

Run all tests and builds:

```bash
make check
```

Full backend test suite (199 tests, SQLite in-memory, no DB required):

```bash
PYTHONPATH=. uv run pytest backend/tests/ -v
```

Phase A tests only (fast subset):

```bash
make phase-a-test
```

Playwright E2E flow test (`Search -> Select -> Route -> Floor switch`):

```bash
cd web-app
bunx playwright install
bun run e2e
```

## Testing Public API Endpoints

Start the backend dev server, then exercise the public API:

```bash
make backend-run   # starts on http://localhost:8000
```

### Buildings

```bash
# List all buildings
curl -s http://localhost:8000/api/v1/buildings | python -m json.tool

# Filter by type
curl -s 'http://localhost:8000/api/v1/buildings?type=academic' | python -m json.tool

# Building detail (replace {id} with a real building ID)
curl -s http://localhost:8000/api/v1/buildings/{id} | python -m json.tool
```

### Rooms

```bash
# List all rooms
curl -s http://localhost:8000/api/v1/rooms | python -m json.tool

# Filter by building
curl -s 'http://localhost:8000/api/v1/rooms?building_id={id}' | python -m json.tool
```

### Facilities

```bash
curl -s http://localhost:8000/api/v1/facilities | python -m json.tool
```

### Bilingual Search

```bash
# Search in Vietnamese or English
curl -s 'http://localhost:8000/api/v1/search?q=thu+vien' | python -m json.tool
curl -s 'http://localhost:8000/api/v1/search?q=library' | python -m json.tool
```

### Routing

```bash
# POST a route request (start_node_id → end_node_id)
curl -s -X POST http://localhost:8000/api/v1/route \
  -H 'Content-Type: application/json' \
  -d '{"start_node_id": 1, "end_node_id": 100}' | python -m json.tool
```

### Dataset Manifest

```bash
curl -s http://localhost:8000/api/v1/datasets/current | python -m json.tool
```

### Private Kiosk Sync API (APP_MODE=private only)

```bash
# Latest active sync manifest (supports ETag/If-None-Match)
curl -i http://localhost:8000/sync/latest

# Download package for a specific version
curl -L -o package.zip http://localhost:8000/sync/package/poc-v2
```

## Data Utilities

Refresh external snapshot:

```bash
uv run --python .venv/bin/python ./scripts/fetch_hustmap_snapshot.py
uv run --python .venv/bin/python ./scripts/promote_hustmap_seed.py
```
