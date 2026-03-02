# Operations Runbook

## PoC Deployment Model

Private plane (LAN/VPN):

- Backend admin/write services
- Directus admin panel (self-hosted)
- QGIS → PostGIS spatial editing
- PostgreSQL + PostGIS
- Dataset exporter and kiosk sync service

Public plane (internet-facing):

- Public web frontend
- Public read-only API
- Self-hosted reverse proxy cache for static assets and cacheable map resources

Current testing mode:

- Local-only self-hosted deployment (`localhost`/LAN), not internet-exposed.

## Dev Database

| Command             | Effect                                      |
| ------------------- | ------------------------------------------- |
| `make db-up`        | Start PostgreSQL 18 + PostGIS 3.6 container |
| `make db-migrate`   | Apply all pending Alembic migrations        |
| `make db-downgrade` | Roll back one migration                     |
| `make db-reset`     | Drop + recreate + re-migrate                |
| `make db-down`      | Stop and remove the container               |

Connection string (default): `postgresql+psycopg://hustnav:hustnav@localhost:5432/hustnav`

PostGIS extensions enabled: `postgis`, `pg_trgm`.

When upgrading from PostgreSQL 17 or older images, run `make db-reset` once.
PostgreSQL 18-based images use `/var/lib/postgresql` as the mounted data path.

## Phase A Pipeline (Legacy — Still Functional)

| Command               | Effect                                                  |
| --------------------- | ------------------------------------------------------- |
| `make seed-ingest`    | Load hustmap baseline into DB (69 buildings, 934 rooms) |
| `make graph-generate` | Extract tile-based graph (3 068 nodes, 3 247 edges)     |
| `make graph-validate` | Run 8 structural checks; exits non-zero on errors       |
| `make dataset-build`  | Export versioned bundle to `data/datasets/<timestamp>/` |
| `make phase-a`        | Run all four steps in order                             |
| `make phase-a-test`   | Run Phase A pytest suite (SQLite in-memory, ~2 s)       |

## Map Pipeline v2 (Preferred)

| Command                                        | Effect                                                                      |
| ---------------------------------------------- | --------------------------------------------------------------------------- |
| `make map-validate-source BUNDLE=<path>`       | Validate a MapBundle v1 directory against JSON Schema contracts             |
| `make map-import-custom BUNDLE=<path>`         | Validate + import a custom MapBundle into DB                                |
| `make map-import-hustmap SNAPSHOT=<path>`      | Import a hustmap snapshot via adapter pipeline                              |
| `make map-build BUNDLE=<path> VERSION=<tag>`   | Full pipeline: import → graph → validate → PMTiles package → dataset export |
| `make map-build SNAPSHOT=<path> VERSION=<tag>` | Same using hustmap adapter                                                  |
| `make map-package VERSION=<tag>`               | Package map assets into `data/maps/<version>/`                              |
| `make map-sync-assets`                         | Fetch self-hosted Protomaps fonts/sprites into `web-app/public/`            |
| `make kiosk-package VERSION=<tag>`             | Build kiosk package ZIP (`kiosk.sqlite` + map/floor assets)                 |
| `make map-publish VERSION=<tag>`               | Validate + atomically publish dataset as 'current'                          |
| `make map-rollback`                            | Restore 'current' from 'last-known-good'                                    |

### Custom Import (from scratch)

```bash
# 1. Prepare a MapBundle v1 directory with all required files
# 2. Validate
make map-validate-source BUNDLE=my-bundle/

# 3. Import + build graph + export
make map-build BUNDLE=my-bundle/ VERSION=custom-v1
```

### Hustmap Refresh

```bash
# 1. Fetch latest snapshot
PYTHONPATH=. uv run python scripts/fetch_hustmap_snapshot.py

# 2. Import via adapter pipeline
make map-build SNAPSHOT=data/hustmap/raw/latest VERSION=hustmap-refresh-v1
```

### PMTiles Packaging

```bash
make map-package VERSION=poc-v2
# Output: data/maps/poc-v2/campus.pmtiles + data/maps/poc-v2/artifacts.json
```

### Publish & Rollback

After building a dataset, publish it as the active version:

```bash
# Publish — validates checksum + required files, then atomic symlink swap
make map-publish VERSION=poc-v2
# data/datasets/current -> poc-v2
# data/datasets/last-known-good -> (previous version, if any)
```

If the new version is bad, roll back instantly:

```bash
make map-rollback
# data/datasets/current -> (previous version from last-known-good)
```

Safety guarantees:

- A dataset that fails checksum verification is never published.
- A dataset with zero buildings or zero graph nodes is blocked.
- The previous version is always retained as `last-known-good`.
- Rollback validates `last-known-good` before restoring it.

### Graph Re-generation

Rerun after any entity changes:

```bash
make graph-generate    # clears existing nodes/edges first
make graph-validate    # verify result
```

### Dataset Export

Create a named version for kiosk deployment:

```bash
PYTHONPATH=. uv run python scripts/build_dataset.py --version poc-v1
# bundle written to data/datasets/poc-v1/
# manifest.json contains version, SHA-256 checksum, and entity counts
```

Verify checksum matches manifest:

```bash
jq -r .checksum data/datasets/poc-v1/manifest.json
```

## Key Checks

- Admin login works and admin/write endpoints are private.
- Dataset export generated with version and checksum (`make dataset-build`).
- Graph validator passes with 0 errors (`make graph-validate`).
- Kiosk can reach all 69 entrances from kiosk node (reported by validator).
- Kiosk startup check and 6-hour periodic sync checks are running (via `/sync/latest`).
- Kiosk offline search/routing still works after LAN disconnect.
- Baseline dataset contains all extracted buildings/rooms and full map assets.
- Per-floor second-layer maps load for all discovered baseline building/floor pairs.
- UI localization uses curated Vietnamese/English content with no auto-translation fallback path.
- Public web search and route preview work without login.
- Public API simple rate-limiting (`60 req/min/IP`) is active; HTTPS is required before internet exposure.
- Web/admin JS dependencies and scripts run with Bun (`bun install`, `bun run ...`).
- All backend tests pass (`PYTHONPATH=. uv run pytest backend/tests/ -v`).

## Public Read-Only API (Phase E)

### Endpoint Inventory

| Method | Path                       | Description                                                           |
| ------ | -------------------------- | --------------------------------------------------------------------- |
| GET    | `/api/v1/buildings`        | List buildings (optional `type` filter)                               |
| GET    | `/api/v1/buildings/geojson`| Building points for map overlays (includes `entrance_node_id`)        |
| GET    | `/api/v1/buildings/{id}`   | Building detail with floor list                                       |
| GET    | `/api/v1/rooms`            | List rooms (optional `building_id` / `floor_id` filter)               |
| GET    | `/api/v1/rooms/{id}`       | Room detail                                                           |
| GET    | `/api/v1/facilities`       | List facilities (optional `type` filter)                              |
| GET    | `/api/v1/facilities/geojson`| Facility points for map overlays                                      |
| GET    | `/api/v1/facilities/{id}`  | Facility detail                                                       |
| GET    | `/api/v1/search?q=`        | Bilingual ranked search across buildings, rooms, facilities           |
| GET    | `/api/v1/nodes/nearest`    | Resolve nearest outdoor-capable node for web geolocation start         |
| POST   | `/api/v1/route`            | Dijkstra shortest-path with outdoor/indoor segment split              |
| GET    | `/api/v1/datasets/current` | Current dataset manifest (version, checksum, created_at, notes)       |

### Architecture Notes

- **Router**: `backend/app/routers/public.py` — included in all app modes (public + private).
- **Services**: `backend/app/services/routing.py` (Dijkstra + segmentation), `backend/app/services/search.py` (ILIKE + scoring).
- **Schemas**: `backend/app/schemas.py` — 14 Pydantic v2 response models.
- **App mode**: When `APP_MODE=public`, the admin router is excluded; public + health routers remain.
- **Deployment hardening**: CORS allowlist (`CORS_ORIGINS`), rate-limit (`RATE_LIMIT_RPM`, default `60 req/min/IP` in public mode), cache headers middleware.

### Routing Response Structure

A successful route returns:

- `total_distance` — sum of all segment distances
- `segments[]` — ordered list, each with `segment_type` (`outdoor` / `indoor`), optional `building_id` / `floor_level`, `distance`, and `nodes[]` with lon/lat (`x`/`y`) steps
- Segment boundary nodes are duplicated at transitions so segment distances sum correctly

If no path exists, the response returns HTTP 404 with:
`{ "detail": "...", "start_node_id": <id>, "end_node_id": <id> }`.

### Search Scoring

Results are ranked by best match across `name`, `name_vi`, `name_en`, `code` fields:

| Match type               | Score |
| ------------------------ | ----- |
| Exact (case-insensitive) | 100   |
| Starts-with              | 80    |
| Contains                 | 60    |

## Graph Validator Checks (Reference)

1. Connectivity — counts of connected components; warns if >1
2. Orphan nodes — all nodes must appear in at least one edge
3. Room coverage — every Room row must have a `node_id`
4. Facility coverage — every Facility row must have a `node_id`
5. Entrance bridging — each entrance has ≥1 edge to an OUTDOOR node
6. Floor hallways — every Floor has ≥1 hallway node
7. Weight sanity — no zero/negative/null edge weights
8. Kiosk reachability — BFS from kiosk reaches all entrance nodes

Run with `--fail-on-warn` to exit non-zero on any warning:

```bash
PYTHONPATH=. uv run python scripts/validate_graph.py --fail-on-warn
```
