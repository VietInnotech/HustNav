# HustNav Technical Design Document (TDD)

## 1. Document Control

- Document: Technical Design Document
- Product: HustNav
- Version: v1.4-draft
- Date: 2026-03-01
- Status: Draft for review
- Related docs: `Brief.md`, `PRD.md`, `docs/architecture/overview.md`, `docs/ops/runbook.md`

## 2. Purpose

Define an implementation-ready technical design for HustNav as a dual-channel platform:

- Offline-first Android kiosk for on-campus navigation
- Public online read-only web map for remote users
- Bilingual runtime UX (Vietnamese + English) for all user-facing apps
- No runtime auto-translation fallback

This design targets PoC delivery and clear separation between private admin/write surfaces and public read-only surfaces.

## 3. Scope

In scope:

- Core service boundaries and data flow
- API design (private + public)
- Offline dataset packaging and kiosk sync protocol
- Client architecture (kiosk, web, Directus admin)
- Two-layer map model (campus layer + building/floor layer)
- Security, observability, and testing strategy
- Deployment topology for PoC

Out of scope:

- Native iOS/mobile app
- Real-time indoor positioning
- Visual graph editor in admin UI
- Full accessibility routing optimization
- Custom-built CRUD forms for spatial entities (use QGIS + PostGIS instead)

## 4. Design Principles

1. Preserve kiosk offline guarantees above all.
2. Keep one authoritative data model and shared routing graph logic.
3. Separate private write plane and public read plane.
4. Favor deterministic, testable services and explicit contracts.
5. Use incremental rollout with rollback-friendly deployment.
6. Optimize for lean-team operability with AI-assisted delivery and low complexity defaults.

## 5. Requirement Traceability

- FR-01/FR-02 -> Search service + resolver service + shared destination index
- FR-03/FR-04 -> Routing engine + map layer contracts (campus + floor-layer)
- FR-05/FR-07 -> Kiosk local DB + sync protocol + atomic dataset activation
- FR-06 -> Directus admin panel (metadata/ops) + QGIS (spatial editing) + import pipeline + dataset orchestration
- FR-08 -> API gateway policy + auth boundaries
- FR-09/FR-10 -> Public web app + public read-only API + caching/rate-limit
- NFR-01..NFR-07 -> Perf budgets, reliability controls, security controls, deployment model

## 6. System Context

### 6.1 High-Level Components

- `android-app` (kiosk client)
- `web-app` (public read-only client)
- `directus` (self-hosted admin operations panel on existing PostgreSQL)
- `QGIS` (desktop spatial editor, connects to PostGIS)
- `backend` (FastAPI services)
- `postgres` (authoritative source, PostgreSQL + PostGIS)
- `dataset-builder` (export bundles for kiosk)
- `reverse-proxy-cache` (self-hosted public cache for static/cacheable responses)
- `floor-map-catalog` (building/floor asset metadata inside dataset bundle)

### 6.2 Network Planes

Private plane (LAN/VPN):

- Directus admin panel
- QGIS → PostGIS spatial editing
- Admin/write API
- Dataset build/export endpoints
- Kiosk sync endpoints
- PostgreSQL + PostGIS

Public plane (internet):

- Public web frontend
- Public read-only API
- Self-hosted reverse proxy cache

Current implementation stage:

- Local-only self-hosted testing (LAN/localhost) before internet exposure.

### 6.3 Proposed Tech Stack

Selection basis:

- Community adoption and official guidance summary in `docs/architecture/community-stack-research.md`.
- Fit for offline kiosk + self-hosted PoC constraints.

- Android kiosk:
  - Language: `Kotlin`
  - Libraries: `Jetpack Compose`, `Room`, `Coroutines/Flow`, `MapLibre Native Android`
- Backend:
  - Language: `Python 3.12`
  - Libraries: `FastAPI`, `Pydantic v2`, `SQLAlchemy 2`, `Alembic`, `psycopg`
- Web apps (public):
  - Language: `TypeScript`
  - Libraries: `React`, `Vite`, `MapLibre GL JS`, `TanStack Query`, `React Router`
  - Runtime/package manager: `Bun` (`bun install`, `bun run`, `bunx`)
- Admin panel:
  - `Directus` (self-hosted, Docker) on existing PostgreSQL schema
  - Auto-generated CRUD UI, Flows for orchestration, Insights for dashboards
  - No custom frontend code required
- Spatial editing:
  - `QGIS` desktop application connected to `PostGIS`
  - For editing nodes, edges, geometries, floor map georeferencing
- Data layer:
  - `PostgreSQL 18` + `PostGIS 3.6` (geometry columns, GIST indexes) + `pg_trgm` for search similarity
  - `GeoAlchemy2` for SQLAlchemy PostGIS integration
  - `JSON Schema` (draft 2020-12) for `MapBundle v1` canonical contracts (`data/contracts/mapbundle-v1/`)
  - `PMTiles` for tiled map asset packaging
- Edge/operations:
  - `Nginx` reverse proxy/cache, `Docker Compose` for local/self-hosted environments
- Tooling/testing:
  - `uv` for Python environment management
  - `pytest`/`httpx` (backend), `JUnit` (Android), `Vitest` + `Playwright` (web via Bun scripts)
  - JS package policy: Bun-first with targeted npm/pnpm fallback only for incompatible edge cases

## 7. Component Design

## 7.1 Backend Service Split

Recommended FastAPI service modules (single codebase, split routers):

- `admin_api` (authenticated writes)
- `public_api` (read-only, rate-limited)
- `sync_api` (kiosk version check + package download metadata)
- `dataset_api` (private export/build operations)

### 7.1.1 API Surface Boundary

Private routes (not publicly exposed):

- `/admin/*`
- `/dataset/*`
- `/sync/*` (allow kiosk network only)

Public routes:

- `/public/search`
- `/public/destinations/{id}`
- `/public/routes`
- `/public/map/*` (if not served directly by self-hosted reverse-proxy cache)

## 7.2 Client Architecture

### 7.2.1 Android Kiosk

Layers:

- Presentation (Compose UI)
- Domain (search, resolve, route use-cases)
- Data (SQLite/Room repositories)
- Sync manager (startup + periodic check, package validation, atomic activation)

Runtime behavior:

- All user-path queries/routing local-first
- No hard dependency on public internet

### 7.2.2 Public Web

Layers:

- UI (map/search/route preview)
- API client (read-only endpoints)
- State/cache layer
- Optional service worker for static caching

Runtime behavior:

- Requires internet
- No mutation operations
- UI language toggle: Vietnamese + English
- Missing translation key/state is handled as content defect; no machine translation fallback.
- During current testing, web/API are hosted locally on LAN/localhost.

### 7.2.3 Admin Panel (Directus)

- Self-hosted Directus instance on existing PostgreSQL + PostGIS database
- Auto-generated forms for bilingual label/metadata editing (buildings, rooms, facilities)
- Directus Flows for import pipeline trigger and dataset build/publish orchestration
- Directus Insights dashboard for sync status and validation results
- File storage for floor-map asset uploads
- Settings interface for system configuration (kiosk origin, sync interval, rate limits)
- Role-based access control via Directus built-in auth

### 7.2.4 Spatial Editing (QGIS + PostGIS)

- QGIS connects directly to PostGIS for spatial data editing
- Nodes, edges, building geometries, and floor map georeferencing edited visually
- QGIS provides topology checks, snapping, undo, and advanced GIS tools
- Edits write directly to authoritative PostgreSQL tables
- After spatial edits, admin triggers import/validation/publish via Directus

## 8. Data Architecture

## 8.1 Authoritative Data Model (PostgreSQL + PostGIS)

Core tables:

- `buildings` — includes `geom geometry(Point, 4326)` + GIST index
- `floors`
- `rooms`
- `facilities` — includes `geom geometry(Point, 4326)` + GIST index
- `nodes` — includes `geom geometry(Point, 4326)` + GIST index
- `edges`
- `data_versions`

Geometry columns are populated from existing `latitude`/`longitude` fields via
Alembic migration `a1b2c3d4e5f6`. Original `lat`/`lon` columns are kept for
backward compatibility.

Key invariants:

- Every routable destination references one valid `node_id`
- Entrance nodes bridge indoor/outdoor graphs
- Graph consistency checks required before dataset publish
- Every discovered `floor` row in baseline floor catalog must reference one floor-map asset record

## 8.2 Map Layering Model (PoC)

Layer 1 (basemap):

- Protomaps OSM extract PMTiles (z0–15): world/street context, styled via `@protomaps/basemaps`.

Layer 2 (campus):

- hustmap campus PMTiles (z16–18): buildings, paths, campus POIs.

Layer 3 (building floor):

- Building-specific floor GeoJSON fetched from API for each discovered baseline floor.
- Route overlays are projected into selected floor coordinate space.
- Floor switcher must preserve route context when transitioning levels.

All three layers are vector-only. No raster tile dependencies at runtime.

## 8.3 Search Index Strategy

PoC strategy:

- PostgreSQL trigram/text index for server-side search
- Precomputed local search index in kiosk dataset export

Ranking order:

1. Exact room code
2. Prefix room code
3. Entity name similarity

## 8.4 Dataset Package Format (Kiosk)

### Manifest v1 (Phase A)

Actual package structure (`data/datasets/poc-v1/`):

- `manifest.json` — version, SHA-256 checksum of payload, build timestamp, entity counts
- `entities/buildings.json`, `entities/floors.json`, `entities/rooms.json`, `entities/facilities.json`
- `graph/nodes.json`, `graph/edges.json`
- `maps/campus/*` (campus layer assets; from `data/hustmap/raw/latest`)
- `maps/floors/<building_id>/<floor_level>/*` (second-layer floor assets; populated in Phase B+)
- `search_index/*` (populated in Phase B+)

### Manifest v2 (Map Pipeline v2)

`build_dataset.py` now optionally emits:

- `source` block: `{ provider, version, imported_at }`
- `artifacts` block: `{ file, sha256, size_bytes }` list (e.g., PMTiles)

PMTiles packaging: `scripts/package_map_assets.py` produces
`data/maps/<version>/campus.pmtiles` + `data/maps/<version>/artifacts.json`
for use in manifest v2 builds. Vector tiles are written via the official
`pmtiles` writer API with MVT + gzip tile payloads.

Integrity:

- Package checksum: SHA-256, stored in `manifest.json`
- Manifest signature: optional post-PoC hardening

## 8.5 MapBundle v1 Canonical Contracts

Location: `data/contracts/mapbundle-v1/`

A MapBundle is a directory containing 8 files validated against JSON Schema
(draft 2020-12):

| File                 | Format                    | Content                               |
| -------------------- | ------------------------- | ------------------------------------- |
| `manifest.json`      | JSON                      | bundle_id, bundle_version, created_at |
| `buildings.geojson`  | GeoJSON FeatureCollection | Building footprints/points            |
| `rooms.geojson`      | GeoJSON FeatureCollection | Room locations                        |
| `facilities.geojson` | GeoJSON FeatureCollection | Facility points                       |
| `pathways.geojson`   | GeoJSON FeatureCollection | Outdoor path linestrings              |
| `entrances.geojson`  | GeoJSON FeatureCollection | Building entrance points              |
| `floors.json`        | JSON array                | Floor catalog                         |
| `attribution.json`   | JSON                      | Source credits                        |

Properties follow **Simple Indoor Tagging** semantics (`level`, `indoor`,
`building`, `ref`, `name`, `name:vi`, `name:en`).

Validation: `scripts/validate_mapbundle.py` runs 6 checks — required files,
schema conformance, referential integrity, floor coverage, bilingual labels,
attribution presence.

## 8.6 Adapter Framework (Map Ingest)

Package: `backend/app/map_ingest/`

**BaseAdapter** (ABC) defines `load(source_path) → StagingData` and
`validate_staging(data) → list[str]`. Two concrete adapters:

| Adapter                | Source                    | Module                      |
| ---------------------- | ------------------------- | --------------------------- |
| `CustomGeoJSONAdapter` | MapBundle v1 directory    | `custom_geojson_adapter.py` |
| `HustmapAdapter`       | `data/hustmap/raw/latest` | `hustmap_adapter.py`        |

**ImportPipeline** orchestrates: adapter.load → validate → staged rebuild →
activate. Activation is a single-transaction full rebuild (delete FK-safe order
then insert). `--dry-run` validates without writing.

CLI: `scripts/import_mapbundle.py --adapter custom|hustmap --source <path>`

## 8.7 Map Construction Pipeline — Phase A (Legacy)

1. Ingest extracted source artifacts from `data/hustmap/raw/latest` into DB (69 buildings, 151 floors, 934 rooms, 16 facilities).
2. Normalize building and room records into canonical DB entities; generate floor catalog from `total_floor` + observed `floor_num` values per building.
3. Extract OUTDOOR graph nodes and edges from hustmap z16 `.pbf` vector tiles:
   - Parse every z16 tile covering the campus bounding box.
   - Emit a node per unique `(lon, lat)` waypoint found in `highway/*` layer features.
   - Emit edges between consecutive vertices of each linestring; weight = haversine distance × highway-type multiplier.
4. Merge nearby OUTDOOR nodes within 5 m radius (591 pairs collapsed).
5. Bridge orphan outdoor segments within 50 m (77 synthetic edges added).
6. Snap building entrance points to nearest outdoor node; emit ENTRANCE nodes bridging indoor <-> outdoor (0 snap failures).
7. Emit INDOOR star topology per floor: one centroid hallway node, spoke edges to each room/facility node on that floor.
8. Validate graph integrity: 8 structural checks (see runbook), kiosk reaches 69/69 entrances.
9. Build dataset package and emit versioned manifest with SHA-256 for atomic kiosk activation.

## 9. Sync Protocol Design

## 9.1 Sync Flow (PoC)

1. Admin publishes dataset version `N`.
2. Kiosk calls private sync endpoint for latest manifest:
   - once at app startup
   - then every 6 hours in background
   - using conditional requests (`ETag` / `If-None-Match`) for lightweight checks
3. If local version != `N`, kiosk downloads package.
4. Kiosk validates checksum and schema compatibility.
5. Kiosk performs atomic activation:
   - Stage into temporary location
   - Validate
   - Swap active pointer
   - Keep previous version for rollback
6. Kiosk logs status and timestamp.

## 9.2 Failure Handling

- Download failure: retain current dataset, retry later
- Checksum mismatch: reject package, alert
- Activation failure: rollback to previous dataset

## 10. API Contract (PoC)

## 10.1 Public Read-Only API — STATUS: IMPLEMENTED (Phase E)

Actual implemented paths (prefix `/api/v1`):

| Method | Path                | Description                                                           |
| ------ | ------------------- | --------------------------------------------------------------------- |
| GET    | `/buildings`        | List buildings (optional `type` filter)                               |
| GET    | `/buildings/geojson`| Building map overlay points (includes `entrance_node_id`)             |
| GET    | `/buildings/{id}`   | Building detail with floor list                                       |
| GET    | `/rooms`            | List rooms (optional `building_id` / `floor_id` filter)               |
| GET    | `/rooms/{id}`       | Room detail                                                           |
| GET    | `/facilities`       | List facilities (optional `type` filter)                              |
| GET    | `/facilities/geojson`| Facility map overlay points                                            |
| GET    | `/facilities/{id}`  | Facility detail                                                       |
| GET    | `/search?q=`        | Bilingual ranked search across buildings, rooms, facilities           |
| GET    | `/nodes/nearest`    | Resolve nearest outdoor-capable node by `lat`/`lon`                   |
| POST   | `/route`            | Dijkstra shortest-path with outdoor/indoor segment split              |
| GET    | `/datasets/current` | Current dataset manifest (version, checksum, created_at, notes)       |

Original design paths (retained for reference):

`GET /public/search?q=...&type=...`

- Returns ranked destination candidates

`GET /public/destinations/{id}`

- Returns destination metadata + floor/building info

`POST /public/routes`

- Body: `{origin, destination_id, mode}`
- Returns route path segments and summary

## 10.2 Private Admin API

`POST /admin/auth/login`

- Local account login, token issuance (also handled by Directus built-in auth)

`POST /admin/import/trigger`

- Trigger import pipeline (from MapBundle path or uploaded file)
- Returns validation results

`GET /admin/import/status`

- Get latest import/validation results

`POST /admin/dataset/build`

- Build dataset from current DB state

`POST /admin/dataset/publish`

- Publish built dataset as current version

`GET /admin/settings`, `PUT /admin/settings`

- System settings (kiosk origin, sync interval, rate limits)

Note: Directus auto-generates CRUD endpoints for all collections (buildings,
rooms, facilities, floors). The above FastAPI endpoints handle orchestration
logic that Directus Flows invoke.

## 10.3 Private Sync API

`GET /sync/latest`

- Returns current dataset manifest

`GET /sync/package/{version}`

- Returns package metadata/download URL or stream

## 10.4 API Governance

- Public API: CORS allowlist, simple rate limiting (`60 req/min/IP` default), request size limits
- Admin API: auth required, audit logging
- Sync API: network allowlist (kiosk/LAN)

## 11. Routing Engine Design

Algorithm:

- **Dijkstra (implemented in Phase A, service layer added in Phase E)**; A\* planned for performance optimization if needed
- Phase A validation: BFS/Dijkstra from kiosk reaches 69/69 entrances; 97.6% of nodes in single main component
- Phase E: `backend/app/services/routing.py` exposes `compute_route()` with outdoor/indoor segment split; boundary nodes duplicated at segment transitions so segment distances sum correctly

Inputs:

- Origin node
- Destination node
- Cost function (distance + optional highway-type penalty multiplier)

Outputs:

- Ordered node path
- Segment metadata (indoor/outdoor/floor transitions)
- Distance estimate

Validation:

- Reject disconnected destinations at publish-time checks

## 12. Security Design

## 12.1 Controls

- HTTPS for public web/API
- Admin endpoints private + authenticated
- Principle of least privilege for DB credentials
- Secret management via environment variables
- Input validation and output encoding
- No runtime auto-translation service or third-party translation dependency

## 12.2 Abuse Controls

- Public API rate-limits by IP/token class
- Optional WAF rules for burst/anomalous patterns
- Endpoint-specific quotas for expensive route requests

## 12.3 Compliance and Attribution

- Maintain OSM attribution (© OpenStreetMap contributors, ODbL) for Protomaps basemap and any OSM-derived data.
- Credit Protomaps project for basemap tooling (BSD-3-Clause).
- Track third-party data source provenance.

## 13. Observability

Metrics:

- Search latency p50/p95
- Route latency p50/p95
- Sync success/failure counts
- Dataset publish duration
- Public API QPS + 4xx/5xx rates

Logs:

- Structured logs with request ID
- Sync lifecycle events
- Admin mutation audit trail

Alerting:

- Public API elevated error rate
- Sync failure spikes
- Dataset publish integrity failures

## 14. Deployment Design

## 14.1 Environments

- Local dev
- Staging (private + public test domains)
- Production

## 14.2 Public Deployment

- Host public web on self-hosted static server behind HTTPS reverse proxy
- Route public API through self-hosted HTTPS reverse proxy
- Enable proxy caching for static map/style assets

## 14.3 Private Deployment

- Host admin API/Directus/database in LAN/VPN segment
- QGIS connects to PostGIS from admin workstation on LAN
- Restrict ingress via firewall/network policy

## 15. Testing Strategy

**Current status: 199 backend tests passing in ~10 s** (SQLite in-memory fixtures; no external DB required).

Phase A tests: `conftest.py`, `test_models.py`, `test_graph_generator.py`, `test_graph_validation.py`, `test_routing_basic.py`, `test_health.py`.

Map Pipeline v2 tests: `test_mapbundle_validation.py`, `test_map_ingest.py` (adapter + import pipeline with dry-run, full import, idempotency, and invalid bundle checks).

Phase E tests: `test_public_api.py` (routing/search/integration), `test_routing_service.py` (8 Dijkstra/segmentation tests), `test_search_service.py` (12 bilingual search + scoring tests), `test_sync_api.py` (private sync API + ETag behavior), `test_geojson_endpoints.py` (map overlay contracts).

Unit tests:

- Search ranking rules
- Localization policy enforcement (no auto-translation fallback path)
- Resolver behavior
- **Routing correctness on fixture graphs (Dijkstra, implemented)**
- Sync manifest/checksum/activation logic

Integration tests:

- Directus metadata edit -> dataset build -> sync manifest
- QGIS spatial edit -> import pipeline -> dataset build -> sync manifest
- Public route API end-to-end with seed data
- Kiosk offline run with network disabled
- Floor-layer render/selection checks for all discovered baseline building floors

Non-functional tests:

- API load test to verify p95 budgets
- Web Core Web Vitals checks
- Security checks for endpoint exposure and auth boundaries
- Dataset completeness check (`buildings`, `floors`, floor-map assets coverage)

## 16. Rollout Strategy

1. Deliver kiosk + Directus admin + QGIS workflow baseline on private plane.
2. Ingest full map baseline and all extracted buildings/rooms into authoritative model.
3. Implement second-layer floor maps per building floor and validate coverage.
4. Harden dataset build/sync and observability.
5. Launch public read-only API behind simple PoC rate limits (local-only test first).
6. Launch public web with staged rollout.
7. Monitor and tune caches/rate-limits.

## 17. Risks and Mitigations

- Incorrect graph data -> pre-publish graph validator and QA checklist
- Kiosk sync corruption -> atomic activation + rollback
- Public API abuse -> rate-limits, caching, WAF
- Performance regressions -> budgets + load/perf gates
- Data licensing issues -> source register + attribution audit

## 18. Open Decisions

- Self-hosted domain names and certificate management approach
- Authentication approach evolution post-PoC (SSO timing)
- Public route API quota limits by client type (simple PoC defaults can be used initially)
