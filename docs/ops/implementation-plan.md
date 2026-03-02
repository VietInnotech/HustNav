# HustNav Implementation Plan

## 1. Plan Control

- Plan: Implementation Plan
- Version: v1.5-draft
- Date: 2026-03-01
- Scope baseline: PRD v1.3
- Related docs: `docs/architecture/technical-design.md`, `PRD.md`, `Brief.md`

## 2. Delivery Strategy

Deliver in controlled increments with explicit acceptance gates:

1. Private core (data, routing, admin, kiosk offline)
2. Floor-layer completion (building-specific floor maps)
3. Sync hardening and observability
4. Local-hosted read-only API and web validation

Each phase must be independently demoable and reversible.

Execution model assumes a lean team augmented by AI coding/research agents.

## 3. Workstreams

- W1 Data & Graph Foundation
- W2 Backend APIs (private + public)
- W3 Android Kiosk
- W4 Admin (Directus + QGIS Workflow)
- W5 Public Web

- W6 Platform/SRE/Security

- W7 QA/Validation

## 4. Milestones and Gates

## M0 Architecture Baseline Approved

Entry criteria:

- TDD reviewed

- Scope assumptions captured

Exit criteria:

- Open questions reduced to launch-critical list
- Repo skeleton and env templates ready

## M1 Private Core Functional (Kiosk + Admin)

Entry criteria:

- M0 complete

Exit criteria:

- Directus is deployed on existing PostgreSQL schema with auto-generated CRUD
- Admin can edit bilingual labels/metadata in Directus
- Admin can trigger import pipeline and view validation results
- Dataset build/publish available via Directus or CLI
- Kiosk can load dataset, search, and route offline
- Initial graph validation tooling available
- Baseline ingestion includes full extracted map and all extracted buildings/rooms
- QGIS can connect to PostGIS and edit spatial entities

## M2 Floor-Layer Coverage Ready

Entry criteria:

- M1 complete

Exit criteria:

- Building/floor asset inventory is complete for baseline floor catalog

- Second-layer floor maps render for every discovered baseline floor

- Floor transition behavior validated in routing UI

## M3 Sync and Reliability Hardened

Entry criteria:

- M2 complete

Exit criteria:

- Startup + 6-hour periodic sync checks with atomic activation working
- Rollback path validated

- Observability baseline (metrics/logs) active
- Reliability tests pass against NFR targets

## M4 Local Web/API Pilot

Entry criteria:

- M3 complete

Exit criteria:

- Read-only API and web app run on local self-hosted stack
- Web app supports search + route preview
- Rate limiting/CORS/cache policies active
- Security exposure checks pass

## 5. Detailed Phase Plan

## Phase A: Data and Routing Foundation (Week 1-2) — STATUS: COMPLETE (2026-02-28)

### Achieved Results

- **Schema**: 7 tables (`building`, `floor`, `room`, `facility`, `graph_node`, `graph_edge`, `data_version`) + `graph_type_enum`; Alembic migration `3817304842cc_initial_schema`; rollback verified.
- **Seed**: 69 buildings, 151 floors, 934 rooms, 16 facilities (parkings); 199 bilingual QA warnings logged, no hard errors.

- **Graph**: 3,068 nodes, 3,247 edges; tile-based extraction from z16 hustmap `.pbf` tiles; 5 m node merge (591 pairs collapsed); 50 m gap-bridge pass (77 synthetic edges added); 0 snap failures.
- **Validator**: 8 structural checks; kiosk node reaches 69/69 entrances (BFS); 13 connected components (12 peripheral, 97.6% main).
- **Tests**: 37 passing in 1.67 s; SQLite in-memory fixtures; covers models, graph generator, graph validation, and basic routing.
- **Dataset**: `data/datasets/poc-v1/` with `manifest.json` (version, SHA-256 checksum, entity counts).
- **Stack frozen**: Python 3.12 / FastAPI / SQLAlchemy 2 / Alembic / psycopg3 / uv; Bun for JS.

Deliverables:

- Final schema migration set for buildings/floors/rooms/facilities/nodes/edges/data_versions
- Graph validator (connectivity, orphan node checks, destination-node mapping checks)
- Seed ingestion pipeline from curated datasets
- Baseline import for full extracted map + all extracted buildings/rooms

Tasks:

- Define DB migrations and constraints
- Build graph validation script/endpoint
- Add dataset export prototype format
- Add deterministic fixture datasets for testing
- Import and verify current baseline (`69` buildings, `934` rooms snapshot)

- Freeze PoC stack choices (language + libraries) in architecture docs before build-out
- Freeze JS package/runtime policy as Bun-first for `web-app`

Acceptance checks:

- [x] Schema migration idempotence verified

- [x] Validator catches intentionally broken fixtures

- [x] Export artifacts follow manifest contract
- [x] Baseline count checks pass for buildings and rooms
- [x] Floor catalog generation is deterministic and includes all discovered floors

## Phase B: Admin Operations Panel and QGIS Workflow (Week 2-3) — STATUS: SUBSTANTIALLY COMPLETE (2026-03-01)

### Achieved Results

- **Admin API**: 9 authenticated endpoints in `backend/app/routers/admin.py` behind JWT `require_admin` dependency: `POST /admin/import`, `POST /admin/graph/generate`, `POST /admin/graph/validate`, `POST /admin/dataset/build`, `POST /admin/dataset/publish`, `POST /admin/dataset/rollback`, `GET /admin/dataset/status`, `GET /admin/dataset/versions`, `GET /admin/ping`.
- **Access control**: `APP_MODE=public` suppresses admin router entirely (Invariant 6/7); `APP_MODE=private` (default for backend-private in compose) exposes full surface.
- **Directus**: Service added to `infra/compose/docker-compose.dev.yml` (directus/directus:11, port 8055) and `docker-compose.poc.yml`. Directus README at `infra/directus/README.md` documents collections, roles, Flows, Insights, and file storage.
- **Schemas**: 9 admin Pydantic request/response models added to `backend/app/schemas.py`.
- **Tests**: 25 endpoint tests in `backend/tests/test_admin_endpoints.py`; total suite **163 passing**.
- **Docker wiring**: PMTiles MIME type (`application/vnd.pmtiles`) added to `infra/nginx/nginx.conf`; Range Request headers added to `web-app/nginx.conf`; tiles COPY added to `web-app/Dockerfile`.

### Remaining Items

- ~~QGIS → PostGIS connection and spatial editing guide not yet written.~~ ✅ — `docs/ops/qgis-spatial-editing.md` written (connection setup, layer config, editing workflows, validation, publishing).
- ~~Settings management (kiosk origin node, sync interval) not yet exposed.~~ ✅ — `GET /admin/settings` and `PUT /admin/settings` endpoints added; `Setting` model (key-value table) auto-seeds defaults (`kiosk_origin_node_id`, `sync_interval_hours`, `rate_limit_rpm`); Directus can introspect the table for UI management.
- Directus Insights dashboard panels not yet created (manual step post-deploy).

Deliverables:

- Directus deployed on existing PostgreSQL schema (self-hosted, Docker)
- Directus configured with roles/permissions for admin auth
- QGIS → PostGIS connection guide for spatial editing
- Import pipeline trigger exposed via Directus custom endpoint or Flows
- Validation result viewer in Directus
- Dataset build/publish orchestration via Directus Flows or API hook
- Sync status dashboard (Directus Insights or custom panel)
- Settings management (kiosk origin, sync interval) via Directus

Tasks:

- Add Directus service to Docker Compose (connects to existing PostgreSQL)
- Configure Directus collections, roles, and field permissions
- Create Directus Flow for import pipeline trigger (calls FastAPI import endpoint)
- Create Directus Flow for dataset build/publish (calls FastAPI dataset endpoints)
- Create Directus Insights dashboard for sync status and validation results
- Write QGIS → PostGIS spatial editing guide (connection, layer setup, editing workflow)
- Expose admin API endpoints for: import trigger, validation results, dataset build, dataset publish
- Configure Directus file storage for floor-map asset uploads

Acceptance checks:

- [x] Admin endpoints protected by JWT; unauthenticated requests rejected
- [x] Admin can trigger import pipeline, graph generate/validate, dataset build/publish/rollback via API
- [x] Admin endpoints not exposed in `APP_MODE=public`
- [x] Directus service added to Docker Compose stacks
- [x] Directus README covers collections, roles, Flows, Insights, floor map uploads
- [ ] Directus UI accessible on admin.hustnav.local with admin auth (pending compose deployment)
- [ ] Admin can edit bilingual labels for buildings/rooms/facilities in Directus (pending Directus collection config)
- [ ] Admin can trigger import pipeline from Directus (pending Flow creation)
- [x] QGIS connects to PostGIS and can edit nodes/edges/geometries — guide at `docs/ops/qgis-spatial-editing.md`
- [ ] Audit logs present for data mutations (Directus built-in, pending Directus deployment)
- [ ] Admin can manage floor-map assets for every discovered building floor (pending Directus deployment)

## Phase C: Kiosk Offline Navigation (Week 3-5)

Deliverables:

- Local search/resolver/routing pipeline
- Map rendering with second-layer building floor maps and floor transitions

- Kiosk diagnostic page (dataset version, sync status)

Tasks:

- Implement local repositories and indices

- Integrate routing engine with local graph

- Build route rendering UX and error states
- Add latency instrumentation
- Implement floor selector and per-floor layer switching
- Add translation-key completeness checks (no runtime auto-translation fallback)

Acceptance checks:

- Kiosk works with network disabled
- Search p95 <= 500ms and route p95 <= 1s on target hardware
- Error handling states match PRD
- Per-floor map rendering works for all discovered baseline floors

## Phase D: Sync Hardening and Ops Baseline (Week 5-6) — STATUS: PARTIALLY COMPLETE

### Achieved Results

- **ETag/If-None-Match**: `GET /api/v1/datasets/current` generates `ETag` header (SHA-256 of `version:checksum`, truncated to 16 chars); returns `304 Not Modified` when `If-None-Match` matches; includes `Cache-Control: no-cache` on 200 responses.
- **Dataset rollback**: `POST /admin/dataset/rollback` endpoint restores last-known-good version (implemented in Phase B).
- **Dataset publish gate**: Validation checks (checksum, entity counts, structural integrity) block bad publishes.

### Remaining Items

- Kiosk startup sync check and 6-hour periodic background schedule (Android-side, Phase C dependency).
- Atomic dataset activation with staged checksum validation on kiosk (Android-side).
- Core telemetry dashboards/alerts (deferred to Phase G).

Deliverables:

- Startup + periodic sync protocol implementation
- Atomic dataset activation + rollback
- Core telemetry dashboards/alerts

Tasks:

- ~~Implement conditional manifest check (`ETag`/`If-None-Match`)~~ ✅
- Implement `/sync/latest` + package fetch flow (kiosk-side)
- Implement startup trigger + 6-hour periodic check schedule (kiosk-side)
- Implement checksum verification and staged activation (kiosk-side)
- ~~Implement rollback command/path~~ ✅
- Configure metrics/logging/alerts

Acceptance checks:

- [x] ETag/If-None-Match on dataset manifest endpoint
- [x] Rollback can restore prior known-good version
- Simulated bad package does not break kiosk
- Sync success/failure metrics emitted

## Phase E: Public Read-Only API (Week 6-7) — STATUS: SUBSTANTIALLY COMPLETE (2026-03-01)

### Achieved Results

- **Endpoints**: public read-only endpoint set wired into FastAPI app factory:
  - `GET /api/v1/buildings` (list + type filter)
  - `GET /api/v1/buildings/geojson` (map overlay points + entrance node metadata)
  - `GET /api/v1/buildings/{id}` (detail with floors)
  - `GET /api/v1/rooms` (list + building/floor filter)
  - `GET /api/v1/rooms/{id}`
  - `GET /api/v1/facilities` (list + type filter)
  - `GET /api/v1/facilities/geojson`
  - `GET /api/v1/facilities/{id}`
  - `GET /api/v1/search?q=` (bilingual ranked search)
  - `GET /api/v1/nodes/nearest` (web geolocation origin helper)
  - `POST /api/v1/route` (Dijkstra shortest-path with segmentation)
  - `GET /api/v1/datasets/current` (dataset manifest for sync)
- **Services**: `backend/app/services/routing.py` (Dijkstra + outdoor/indoor segment split), `backend/app/services/search.py` (bilingual ILIKE with relevance scoring).
- **Schemas**: 14 Pydantic v2 response models in `backend/app/schemas.py`.
- **Tests**: backend suite now **199 passing**, including public API, GeoJSON contracts, routing/search services, and private sync API tests.
- **Execution note**: Phase E was built before Phase B because the public API directly leverages the Phase A data foundation and unblocks Phase F (Public Web App).

### Remaining Items

- Abuse/error monitoring (deferred to Phase G)
- HTTPS reverse proxy activation (deferred to Phase G/internet rollout)

### Closed Items (previously listed as deferred)

- ~~CORS allowlist enforcement~~ ✅ — `CORSMiddleware` active in `backend/app/main.py`; `APP_MODE=public` restricts to GET/OPTIONS; origins from `CORS_ORIGINS` env.
- ~~Simple PoC rate-limit policies (`60 req/min/IP`)~~ ✅ — `RateLimitMiddleware` active on `/api/` paths in `APP_MODE=public`; returns 429 with `Retry-After` header; configurable via `RATE_LIMIT_RPM` env.
- ~~Cache headers for static/cacheable responses~~ ✅ — `CacheHeaderMiddleware` in `backend/app/middleware.py`; stable entity paths (`/buildings`, `/rooms`, `/facilities`) get `public, max-age=300, stale-while-revalidate=60`; dynamic paths (`/search`, `/route`) get `no-store`; configurable via `CACHE_STABLE_MAX_AGE` env.

Deliverables:

- ~~Public search/destination/route endpoints~~ ✅
- Self-hosted reverse proxy config with HTTPS (design-ready, activation deferred)
- CORS allowlist and simple PoC rate-limit policies (deferred)
- Local-host deployment profile for testing (`localhost`/LAN) ✅

Acceptance checks:

- [x] Public endpoints are read-only
- [x] CORS preflight configured for allowed origins (`CORS_ORIGINS` env)
- [x] Rate-limit middleware active (`60 req/min/IP`, configurable)
- [x] Cache headers on stable entity endpoints (`public, max-age=300`)
- [ ] CORS and rate-limit behavior validated with integration/load tests
- [x] API is reachable only via local test topology in this stage

## Phase F: Public Web App (Week 7-8) — STATUS: SUBSTANTIALLY COMPLETE (2026-03-01)

### Achieved Results

- **Basemap**: Protomaps PMTiles regional extract (`web-app/public/tiles/basemap.pmtiles`) — 8.2 MB, 228 tiles, z0–15, bbox `105.78–105.91 / 20.96–21.06` (HUST + buffer). Source: `build.protomaps.com/20260228.pmtiles` (v4.13.7 daily build). Default URL switched to `/tiles/basemap.pmtiles` in `web-app/src/map/config.ts`.
- **`make map-extract-basemap`**: Makefile target with `BASEMAP_BBOX`, `BASEMAP_MAXZOOM`, `BASEMAP_SOURCE`, `BASEMAP_OUTPUT` variables. Requires `~/.local/bin/pmtiles` (v1.30.0).
- **MapView**: Rewritten with MapLibre GL JS 4.7.1 + `@protomaps/basemaps` 5.7.1 for all-vector rendering. Basemap style uses `layers()` from `@protomaps/basemaps` (light flavour).
- **FloorSelector**: Component for per-floor map switching (`web-app/src/components/FloorSelector.tsx`).
- **Full web flow**: `App.tsx` wires Search → Detail → Route → Map (search/detail/route view states). `SearchBar`, `DetailPanel`, `RoutePanel` components implemented.
- **API client**: `web-app/src/api/client.ts` — typed fetch wrapper for all 9 public endpoints. `useApi.ts` hook with React Query.
- **i18n**: `web-app/src/i18n.tsx` with Vietnamese default + English toggle (Invariant 3).
- **Build**: 96 modules, ~802 KB maplibre chunk. Bun dev/build commands documented.

### Remaining Items

- No-login end-to-end web flow not formally tested against latest Chrome/Safari/Edge.

### Closed Items (previously listed as remaining)

- ~~Campus-specific style layers (rooms, facilities, route overlay GeoJSON) on top of basemap — not yet wired.~~ ✅ — GeoJSON API endpoints (`/buildings/geojson`, `/facilities/geojson`) return FeatureCollections with `Cache-Control: public, max-age=300`. `MapView.tsx` renders building markers (navy circles) and facility markers (green circles) as interactive MapLibre data layers with labels. Click handlers fire `onBuildingClick`/`onFacilityClick` → App.tsx transitions to detail view.
- ~~Route overlay rendering on map (segments from `/route` response → map polyline).~~ ✅ — `MapView.tsx` draws route segments as polylines with start/end markers and `fitBounds` via `drawRoute()`/`clearRoute()`.
- ~~Web Vitals instrumentation not added.~~ ✅ — `web-app/src/vitals.ts` measures LCP/INP/CLS via `web-vitals@5.1.0`; logs PASS/WARN in dev; sends to `VITE_VITALS_ENDPOINT` via `sendBeacon` in production.
- ~~Mobile/desktop responsive layout not fully validated.~~ ✅ — Mobile side panel now `max-height: 55vh` bottom sheet with shadow/border-radius; WCAG 2.5.5 touch targets (48px search items, 44px floor buttons); meta tags enhanced (theme-color, viewport, mobile-web-app-capable).

Deliverables:

- All-vector basemap (Protomaps OSM extract + campus PMTiles + floor GeoJSON)
- Public web map UI
- Search + route preview flow
- Mobile and desktop responsive behavior

Tasks:

- Extract Protomaps basemap PMTiles for HUST bbox (`make map-extract-basemap`)
- Download and place basemap font PBFs and sprite sheets in `web-app/public/`
- Add `@protomaps/basemaps` dependency to web-app
- Rewrite MapView component: replace OSM raster source with all-vector PMTiles sources
- Wire `@protomaps/basemaps` style layers (light flavor, bilingual labels)
- Port campus-specific style layers from hustmap style to `source: "campus"`
- Add floor selector component with GeoJSON overlay from API
- Implement map view and search panel
- Integrate public read-only API
- Add loading/error/empty states
- Add web vitals instrumentation
- Ensure Bun-based dev/build/test commands are documented and reproducible

Acceptance checks:

- No-login web flow works end-to-end
- Latest Chrome/Safari/Edge verified
- Core Web Vitals targets tracked in pilot
- Web app is validated in local self-hosted test environment

## Phase G: Pilot Hardening and Launch Readiness (Week 8-9)

Deliverables:

- Security review checklist closure
- Pilot runbook and on-call checklist
- Optional internet-exposure cutover plan with rollback (post local validation)

Tasks:

- Perform endpoint exposure audit
- Finalize backup/recovery and incident playbooks
- Run load and chaos drills
- Freeze release candidate

Acceptance checks:

- All critical risks mitigated or accepted
- Go-live checklist signed off
- Rollback drill completed

## 6. Dependency Map

Critical dependencies:

- Data model finalization before full API/client integration
- Routing validator before dataset publish confidence
- Sync protocol stability before pilot
- Public API readiness before web app launch

External dependencies:

- Domain and TLS certificates
- Self-hosted reverse proxy/server setup
- Target kiosk hardware availability
- Complete floor-map assets for all discovered baseline floors

## 7. Testing and Quality Gates

Per phase gate:

- Unit and integration tests for changed modules
- Contract tests for API schemas
- Regression checks for offline kiosk flows
- Security checks for admin/public boundary
- Localization tests that ensure no auto-translation fallback path

Pre-launch gate:

- NFR performance results documented
- Error budget and alerting thresholds set
- Incident response runbook reviewed
- Floor-layer completeness report approved

## 8. Risk Register

- R1 Graph data quality causes invalid routes
  - Mitigation: mandatory graph validator and publish gate
- R2 Sync corruption causes kiosk outage
  - Mitigation: staged activation + checksum + rollback
- R3 Public API abuse causes instability
  - Mitigation: simple rate limiting, proxy caching, basic WAF rules if needed
- R4 Ambiguous requirements cause rework
  - Mitigation: weekly design review and decision log
- R5 Licensing/attribution gaps
  - Mitigation: source registry and attribution checklist
- R6 Missing/incomplete floor-map assets block second-layer quality
  - Mitigation: release-blocking floor coverage gate + explicit QA signoff before publish

## 9. Governance and Cadence

- Weekly architecture review
- Twice-weekly implementation sync
- Weekly risk review with updated mitigation status
- Decision log maintained in docs with owner/date

## 10. Immediate Next Actions

**Phases A, B, D (backend-side), E, and F are substantially or fully complete.**
Test suite: **199 tests passing** (including sync API, GeoJSON contract, migration, and route contract checks).
Web-app test suite: **39 vitest tests passing** (3 prior + 36 new component/i18n/API tests).

Highest-priority remaining work:

### Close Phase F gaps (Public Web)

1. ~~Wire route segments from `POST /api/v1/route` response as a GeoJSON polyline overlay on the MapLibre map.~~ ✅
2. ~~Add campus-specific source/style layers (rooms, facilities markers) on top of the Protomaps basemap.~~ ✅
3. Validate no-login end-to-end flow (`Search → Select → Route → Map`) in Chrome, Safari, Edge.

### Close Phase B gaps (Admin — deployment-dependent)

4. Configure Directus collections, roles, and Flows against a deployed Directus instance (`make directus-up`).
5. Create Directus Insights dashboard panels (sync status, validation results).

### Phase C: Kiosk Offline Navigation (Android)

6. Begin Android kiosk app implementation: local SQLite dataset loading, search, routing, MapView rendering offline.
7. Implement floor selector and per-floor layer switching on kiosk.
8. Validate kiosk search p95 ≤ 500 ms and route p95 ≤ 1 s on target hardware.

### Phase D: Sync Hardening (kiosk-side)

9. Implement kiosk startup sync check and 6-hour periodic background check.
10. Implement atomic dataset activation with checksum validation on kiosk.

### Phase G: Pilot Hardening

11. Run endpoint exposure audit, security checklist, load tests.
12. Write pilot runbook and on-call checklist.
13. Freeze release candidate.

### Completed This Session

- ✅ ETag/If-None-Match on `GET /api/v1/datasets/current` (Phase D)
- ✅ Cache headers middleware for API responses (Phase E/G)
- ✅ Settings management endpoint `GET/PUT /admin/settings` (Phase B)
- ✅ QGIS → PostGIS spatial editing guide (Phase B)
- ✅ Web Vitals instrumentation with `web-vitals@5.1.0` (Phase F)
- ✅ Mobile responsive polish — touch targets, bottom sheet panel (Phase F)
- ✅ Alembic migration for `setting` table
- ✅ 15 new backend tests (ETag, cache headers, settings endpoints)
- ✅ Web app build verified (98 modules, no errors)
- ✅ GeoJSON API endpoints for buildings and facilities — `GET /api/v1/buildings/geojson`, `GET /api/v1/facilities/geojson` (Phase E/F)
- ✅ Interactive map data layers — building markers (navy), facility markers (green) with labels and click-to-detail (Phase F)
- ✅ Map click → detail view wiring in App.tsx (Phase F)
- ✅ Fixed `HTTP_422_UNPROCESSABLE_ENTITY` deprecation → `HTTP_422_UNPROCESSABLE_CONTENT` (Phase E)
- ✅ Fixed mapbundle validator schema path resolution (relative → repo-root-anchored)
- ✅ 12 new GeoJSON endpoint tests (Phase E)
- ✅ Total test suite: 199 passing, 0 failures
- ✅ Vitest jsdom environment setup + test-setup.ts for MapLibre GL compat (Phase F)
- ✅ 36 new web-app component/i18n/API tests: DetailPanel (9), RoutePanel (7), FloorSelector (6), i18n (6), API client (8)
- ✅ Web-app test total: 39 passing (vitest)
- ✅ Fixed JWT test secrets to ≥32 bytes — eliminated all 42 InsecureKeyLength warnings
- ✅ Infra `.env.example` for Docker Compose PoC deployment
- ✅ Added private kiosk sync API: `GET /sync/latest` (ETag) and `GET /sync/package/{version}` (Phase D)
- ✅ Added route helper endpoint: `GET /api/v1/nodes/nearest` for web geolocation-origin selection (Phase F)
- ✅ Added floor overlay metadata fields on `floors`: `overlay_min_lon`, `overlay_min_lat`, `overlay_max_lon`, `overlay_max_lat` (Phase F data contract)
- ✅ Added migration chain fixes: `setting` → `settings` rename + floor overlay bounds columns
- ✅ Added dataset packaging v3 scripts: `export_kiosk_sqlite.py`, `build_kiosk_package.py`, `generate_floor_placeholders.py`, `qa_floor_assets.py`
- ✅ Enforced publish gate checks for `package.zip` + `manifest.kiosk_package.checksum` parity
- ✅ Web app improvements: user-selectable start node, GPS-to-nearest-node, FloorSelector integration, floor image overlay rendering, i18n-driven map language, map-click building routing via `entrance_node_id`
- ✅ Switched map style glyph/sprite defaults to self-hosted paths (`/fonts`, `/sprites`)
- ✅ Added `scripts/fetch_protomaps_assets.py` + `make map-sync-assets` to stage local Protomaps fonts/sprites (no runtime remote glyph/sprite dependency)
- ✅ Added Playwright E2E scaffold (`web-app/playwright.config.ts`, `web-app/e2e/search-route-floor.spec.ts`) for cross-browser no-login flow coverage
- ✅ Simplified admin nginx routing to rely on Directus native auth behind private network boundary
- ✅ Android kiosk module scaffold implemented (`android-app`): Compose UI, local SQLite store, weighted A* router, startup + periodic sync manager/worker, routing + localization unit tests
- ✅ Backend test suite now: 199 passing (including new `/sync/*` and migration guard tests)
