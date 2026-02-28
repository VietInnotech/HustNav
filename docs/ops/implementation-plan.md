# HustNav Implementation Plan

## 1. Plan Control

- Plan: Implementation Plan
- Version: v1.3-draft
- Date: 2026-02-28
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

## Phase B: Admin Operations Panel and QGIS Workflow (Week 2-3)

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

- Directus UI accessible on admin.hustnav.local with admin auth
- Admin can edit bilingual labels for buildings/rooms/facilities in Directus
- Admin can trigger import pipeline from Directus and see pass/fail results
- Admin can publish dataset from Directus
- QGIS connects to PostGIS and can edit nodes/edges/geometries
- Audit logs present for data mutations
- Admin can manage floor-map assets for every discovered building floor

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

## Phase D: Sync Hardening and Ops Baseline (Week 5-6)

Deliverables:

- Startup + periodic sync protocol implementation
- Atomic dataset activation + rollback
- Core telemetry dashboards/alerts

Tasks:

- Implement `/sync/latest` + package fetch flow
- Implement conditional manifest check (`ETag`/`If-None-Match`)
- Implement startup trigger + 6-hour periodic check schedule

- Implement checksum verification and staged activation
- Implement rollback command/path
- Configure metrics/logging/alerts

Acceptance checks:

- Simulated bad package does not break kiosk

- Rollback can restore prior known-good version
- Sync success/failure metrics emitted

## Phase E: Public Read-Only API (Week 6-7) — STATUS: SUBSTANTIALLY COMPLETE (2026-03-01)

### Achieved Results

- **Endpoints**: 9 public read-only endpoints wired into FastAPI app factory:
  - `GET /api/v1/buildings` (list + name/code filter)
  - `GET /api/v1/buildings/{id}` (detail with floors)
  - `GET /api/v1/rooms` (list + building/floor filter)
  - `GET /api/v1/rooms/{id}`
  - `GET /api/v1/facilities` (list + type filter)
  - `GET /api/v1/facilities/{id}`
  - `GET /api/v1/search?q=` (bilingual ranked search)
  - `POST /api/v1/route` (Dijkstra shortest-path with segmentation)
  - `GET /api/v1/datasets/current` (dataset manifest for sync)
- **Services**: `backend/app/services/routing.py` (Dijkstra + outdoor/indoor segment split), `backend/app/services/search.py` (bilingual ILIKE with relevance scoring).
- **Schemas**: 14 Pydantic v2 response models in `backend/app/schemas.py`.
- **Tests**: 53 new tests (33 endpoint integration + 8 routing service + 12 search service); total suite **138 passing** in ~5 s.
- **Execution note**: Phase E was built before Phase B because the public API directly leverages the Phase A data foundation and unblocks Phase F (Public Web App).

### Remaining Items (deferred to deployment hardening)

- CORS allowlist enforcement (config exists in nginx, not yet active in dev)
- Simple PoC rate-limit policies (`60 req/min/IP`)
- Cache headers for static/cacheable responses
- Abuse/error monitoring
- HTTPS reverse proxy activation

Deliverables:

- ~~Public search/destination/route endpoints~~ ✅
- Self-hosted reverse proxy config with HTTPS (design-ready, activation deferred)
- CORS allowlist and simple PoC rate-limit policies (deferred)
- Local-host deployment profile for testing (`localhost`/LAN) ✅

Acceptance checks:

- [x] Public endpoints are read-only
- [ ] CORS preflight succeeds for allowed origin only
- [ ] Rate-limit behavior validated with load tests
- [x] API is reachable only via local test topology in this stage

## Phase F: Public Web App (Week 7-8)

Deliverables:

- Public web map UI
- Search + route preview flow
- Mobile and desktop responsive behavior

Tasks:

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

**Phase A and Phase E are complete.** Phase E was executed before Phase B because
the public read-only API builds directly on the Phase A data foundation and
unblocks Phase F (Public Web App).

Recommended next phase: **Phase B (Admin Operations Panel and QGIS Workflow)** — deploys
Directus on existing PostgreSQL, sets up QGIS spatial editing workflow, and
exposes import/publish orchestration that feeds data to the already-functional
public API.

1. Add Directus to Docker Compose stack (connects to existing PostgreSQL + PostGIS).
2. Configure Directus collections, roles, permissions, and Flows for import/publish orchestration.
3. Write QGIS → PostGIS connection and spatial editing guide.
4. Expose admin API endpoints for import trigger, validation results, and dataset build/publish.
5. Run full regression suite (`PYTHONPATH=. uv run pytest backend/tests/ -v`) before merging any Phase B change.
6. After Phase B, Phase F (Public Web App) can proceed — the public API it depends on is already live.
