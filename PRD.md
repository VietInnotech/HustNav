# Product Requirements Document (PRD)

## Document Control

- Product: `HustNav`
- Version: `PoC v1.3`
- Last updated: `2026-02-27`
- Related docs: `Brief.md`, `AGENTS.md`, `PLANS.md`
- Documentation language: English
- Runtime languages for PoC UX: Vietnamese + English (bilingual)

## 1. Scope

This PRD defines PoC requirements for a campus navigation platform with two channels:

- Offline-capable Android kiosk
- Public online web map

Current deployment stage for implementation/testing is local self-hosting on LAN/localhost.

In scope:

- Search and destination resolution
- Indoor/outdoor route generation
- Map rendering for guidance
- Second-layer building/floor map support
- Kiosk offline runtime behavior

- Admin data management and kiosk sync
- Public read-only web experience

Out of scope:

- Voice UI
- Native mobile app clients
- Real-time indoor positioning

- Accessibility-optimized routing
- Visual graph editing in admin panel
- Custom-built CRUD forms for spatial entities (use QGIS + PostGIS instead)

## 2. Personas and Primary Use Cases

- Student (on campus): find classroom quickly between sessions.
- Visitor (on campus): find office/facility with minimal assistance.
- Visitor (off campus): use public web to plan destination before arrival.

- Admin (spatial): edit nodes, edges, and geometries in QGIS connected to PostGIS.
- Admin (operations): manage metadata, trigger imports, publish datasets, and monitor sync via Directus.

## 3. Functional Requirements

### FR-01 Unified Search

Priority: `P0`

Requirement:

- System must allow bilingual search (Vietnamese + English) by classroom code, department, office, and facility type.
- Search behavior must be consistent across kiosk and public web.
- Search must support partial matches and ranked results.
- System must not rely on automatic translation fallback for missing labels/content.

Acceptance criteria:

- Input `D9-2` returns matches including `D9-201`.
- Exact room code match ranks above partial/text similarity matches.
- Empty/no-match input returns safe, user-friendly state.
- Missing translated label is surfaced as content QA issue, not machine-translated at runtime.

### FR-02 Destination Resolution

Priority: `P0`

Requirement:

- Selected search result must resolve to a unique routable destination node/record.
- Ambiguous names must require explicit user disambiguation.

Acceptance criteria:

- Each selected result maps to valid graph destination.

- Disambiguation includes building/floor context.

### FR-03 Route Generation (Indoor + Outdoor)

Priority: `P0`

Requirement:

- Routing engine must support weighted-graph A\*.
- Kiosk mode uses fixed start node.
- Web mode supports user-selected start (and optional browser geolocation if permitted).
- Route output supports outdoor and indoor segment chaining.

Acceptance criteria:

- Valid destination returns route steps or explicit `no route found`.
- Indoor destination includes both segments where applicable.
- Route output contains ordered node path and estimated distance.

### FR-04 Map Rendering

Priority: `P0`

Requirement:

- System must render campus and floor maps with route overlays.
- System must indicate current floor and floor transitions.
- System must support second-layer building maps for all discovered floors in baseline data.

Acceptance criteria:

- Route geometry aligns with map coordinates.
- Multi-floor paths show floor transitions correctly.
- For every discovered building floor in baseline data, floor selector opens the corresponding floor map layer and route overlay.

### FR-05 Kiosk Offline Runtime

Priority: `P0`

Requirement:

- Kiosk user features must run without network once dataset exists locally.
- Search and pathfinding must execute locally.

Acceptance criteria:

- With LAN disconnected, kiosk can still search and route.

- Sync endpoint failure never disables existing local dataset.
- Kiosk can serve all PoC baseline map areas from local extracted dataset.
- Local dataset baseline includes full extracted map and all extracted buildings/rooms (`69` buildings, `934` rooms in current baseline snapshot).

### FR-06 Admin Data Management

Priority: `P1`

Requirement:

- Spatial data (nodes, edges, building geometries, floor map georeferencing) is edited in QGIS connected to PostGIS. No custom spatial CRUD UI is built.
- Directus (self-hosted, on existing PostgreSQL schema) provides the admin operations panel for:
  - Bilingual label/metadata editing (buildings, rooms, facilities)
  - Import pipeline trigger (upload MapBundle or trigger from staging path)
  - Validation result viewer (graph checks, bilingual QA warnings)
  - Dataset build/publish orchestration
  - Dataset version history and rollback

  - Kiosk sync status monitoring
  - System settings (kiosk origin node, sync interval, rate limits)
  - Floor map asset upload/attachment per building floor

- Admin must export versioned dataset bundles.

Acceptance criteria:

- Admin can edit bilingual labels for rooms/buildings in Directus.
- Admin can trigger import pipeline from Directus and see validation results.
- Admin can publish dataset with version metadata and integrity checksum.

- Admin can attach/update floor-map assets for every discovered building floor in baseline data.
- Spatial entity edits (nodes, edges, geometries) are performed in QGIS, not in the admin panel.

### FR-07 Kiosk Dataset Sync

Priority: `P1`

Requirement:

- Kiosk compares local dataset version with backend version.
- PoC sync uses simple hybrid policy: admin publishes datasets, kiosk auto-checks manifest at app startup and every 6 hours.

- New dataset installation must be atomic.
- Kiosk logs sync status and timestamp.
- Manifest checks should use conditional requests (`ETag`/`If-None-Match`) to minimize traffic.

Acceptance criteria:

- Admin-triggered update performs version check and update on mismatch.
- Startup check runs once at app launch and periodic check runs in background on schedule.

- No-change manifest check returns lightweight response (`304 Not Modified` or equivalent).
- Failed update preserves last valid dataset.
- Sync status visible in diagnostics.

### FR-08 Access Control Boundaries

Priority: `P1`

Requirement:

- Admin/write endpoints require authentication and are not publicly exposed.
- Public web uses read-only API endpoints.

Acceptance criteria:

- Unauthenticated requests to admin endpoints are rejected.

- Public endpoints cannot mutate data.

### FR-09 Public Web Experience

Priority: `P1`

Requirement:

- Public web app must provide read-only search, destination detail, map view, and route preview.

- Public web app must support current major desktop/mobile browsers.

Acceptance criteria:

- Web user can complete search -> select -> route flow without login.

- Route view is functional on latest Chrome, Safari, and Edge.

### FR-10 Public API Delivery

Priority: `P1`

Requirement:

- Public read-only API must support CORS policy for web client origin(s).
- Responses for static/rarely changing map assets should be cacheable via self-hosted reverse-proxy cache.
- Public API should enforce simple baseline rate limiting suitable for PoC traffic.

Acceptance criteria:

- Browser CORS preflight succeeds for allowed origin.
- Cached asset responses include cache headers.
- Default limit is `60 requests/minute/IP` for public endpoints in PoC (configurable).

- Excess request bursts are throttled with clear error code (`429`).

## 4. Non-Functional Requirements

### NFR-01 Performance

Kiosk:

- Search latency: `p95 <= 500ms`
- Route computation latency: `p95 <= 1s`

Public web:

- Core Web Vitals at p75: `LCP <= 2.5s`, `INP <= 200ms`, `CLS <= 0.1`
- Read-only API latency target: `p95 <= 600ms` under expected PoC load

### NFR-02 Reliability

- Kiosk offline mode available whenever valid local dataset exists.
- Kiosk crash-free session rate target: `>= 99.5%`.
- Public web uptime target during pilot: `>= 99.0%`.

### NFR-03 Data Integrity

- Dataset install must be all-or-nothing.
- Version + checksum validated before activation.
- Rollback to previous dataset on failed activation.
- External reference datasets (including `hustmap.com`) require manual verification before publish.

### NFR-04 Security

- Public web/API must use HTTPS.
- Public read-only API requires abuse controls (rate limiting/WAF policy).
- Admin/write APIs remain private to LAN/VPN deployment boundary.
- Entire stack is self-hosted (no managed cloud dependency required for PoC runtime).
- Current PoC testing deployment remains local-only; internet exposure is a later rollout step.

### NFR-05 Scalability

- Support multiple buildings/floors in one dataset.
- Preserve architecture path for future multi-kiosk and higher public traffic.

### NFR-06 Usability

- Kiosk remains touch-first with large controls and high contrast.
- Public web remains usable on desktop and mobile browsers.
- Minimal interaction steps to reach route view.
- Kiosk, public web, and admin UI provide bilingual labels/content where applicable.
- No auto-translation fallback at runtime; untranslated strings fail QA and must be fixed in source content.

### NFR-07 Operability (Lean Team)

- Defaults should favor simple self-hosted operations over complex distributed tooling.
- Sync, caching, and rate-limiting configurations must be easy to audit and change.

- AI-agent-assisted delivery should still preserve explicit code review and verification gates.

## 5. Data Model Overview

Core entities:

- `Building(id, name, code)`

- `Floor(id, building_id, level, map_asset)`

- `Room(id, building_id, floor_id, room_code, label, node_id)`
- `Facility(id, type, label, node_id)`
- `Node(id, graph_type, x, y, floor_id?, building_id?)`
- `Edge(id, from_node, to_node, weight, bidirectional)`
- `DataVersion(id, version, checksum, created_at)`

Model rules:

- Indoor and outdoor routing share node abstraction.
- Entrance nodes bridge outdoor and indoor graphs.
- Destination entities must map to routable nodes.
- Floor catalog is built from source floor metadata and all discovered floors must be represented in PoC dataset exports.

## 6. Core System Flows

Kiosk flow:

1. User searches destination.
2. System ranks results.
3. User selects destination.

4. Router uses fixed kiosk origin and computes path.

5. UI renders route.

Public web flow:

1. User opens public site and searches destination.
2. User selects destination and start mode.
3. Router computes path via read-only API.
4. UI renders route preview.

Admin flow (spatial editing):

1. Admin edits spatial data (nodes, edges, geometries) in QGIS connected to PostGIS.
2. Admin exports MapBundle or edits PostGIS tables directly.
3. Admin triggers import/validation via Directus panel.
4. Admin reviews validation results and publishes dataset.

5. Kiosk performs startup and periodic manifest checks, then updates on version mismatch.

Admin flow (metadata editing):

1. Admin edits bilingual labels, room metadata, or settings in Directus.
2. Admin triggers dataset rebuild and publish via Directus.
3. Kiosk syncs on next check.

## 7. Error Handling Requirements

- No results: show retry guidance and sample queries.
- Ambiguous result: require explicit selection.
- No route found: show clear error state.
- Sync failure: keep existing dataset, log reason, allow retry.
- Public API unavailable: web shows recoverable service-unavailable state.

## 8. Deployment Model

Private plane (LAN/VPN):

- Directus admin panel (self-hosted)
- Admin/write API (FastAPI)
- Dataset export/sync services
- PostgreSQL + PostGIS
- QGIS connects to PostGIS for spatial editing

Public plane (internet-facing):

- Public web frontend
- Public read-only API gateway/service
- Self-hosted reverse proxy cache for static assets and cacheable map resources

## 9. Release Phases

- Phase 1: Full-campus baseline ingestion (full map + all extracted buildings)
- Phase 2: Indoor/outdoor route chaining
- Phase 3: Building-specific floor-map layer rollout (second-layer)
- Phase 4: Directus admin panel + QGIS spatial editing workflow
- Phase 5: Versioned sync hardening
- Phase 6: Public web release with read-only API

## 10. Validation Plan

Functional validation:

- Search behavior checks by entity type across kiosk and web
- Route correctness checks for representative destinations
- Floor-layer coverage checks for every discovered building floor map
- Kiosk offline test with LAN disconnected
- Sync success/failure scenarios
- Public web no-login route-preview flow
- Localization QA checks verify no machine-translation fallback path exists

Non-functional validation:

- Kiosk latency benchmarking on target hardware
- Public web Core Web Vitals tracking
- API rate-limit and abuse-path tests
- Dataset corruption and rollback scenario tests

## 11. Risks and Mitigations

- Indoor map inaccuracies -> enforce map QA checklist.
- Graph modeling errors -> validate connectivity before publish.
- Large map datasets -> tune indexes and tile caching.
- Sync corruption risk -> atomic install + checksum + rollback.
- Public traffic abuse risk -> rate limiting + WAF + monitoring.
- Third-party data/legal risk -> treat external sources as seed only and validate licensing.

## 12. Open Questions

- Which self-hosted domain names should be used for public and admin endpoints when internet exposure starts?
- What minimum acceptable search quality threshold should be enforced for ambiguous names?
