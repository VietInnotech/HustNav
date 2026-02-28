# Product Brief

## Document Control

- Product: `HustNav` (working name: `HUST Smart Navigation`)
- Platforms: Android kiosk + public web + Directus admin (self-hosted)
- Version: `PoC v1.3`
- Last updated: `2026-02-27`
- Documentation language: English
- Runtime languages for PoC UX: Vietnamese + English (bilingual)

## 1. Product Vision

HustNav provides one campus navigation experience across two channels:

- On-campus offline kiosk for immediate wayfinding
- Public online web map for pre-arrival and remote lookup

The system supports indoor and outdoor navigation with shared data.
For PoC, map experience is two-layer:

- Layer 1: full campus map.
- Layer 2: building-specific floor maps.

## 2. Problem Statement

Current campus wayfinding is fragmented and manual.

Pain points:

- New students lose time locating classrooms and service offices.
- Visitors do not know building layouts or department locations.
- Complex multi-floor buildings create repeated "where is room X" interruptions for staff.
- There is no centralized channel for both on-campus and off-campus users.

## 3. Target Users

Primary:

- First-year students
- Exchange students
- Parents and visitors

Secondary:

- Faculty and administrative staff
- Prospective students planning visits before arrival

## 4. Product Goals and Non-Goals

Goals for PoC:

- Reduce time-to-destination lookup for common classroom/office queries.
- Provide reliable route guidance from kiosk location to destination room/facility.
- Keep kiosk routing fully available offline after dataset sync.
- Provide a public web version for remote search and route preview.
- Enable admins to maintain metadata, trigger imports, and publish datasets without rebuilding clients.

Non-goals for PoC:

- Real-time positioning indoors
- Voice interaction
- Native mobile app release
- Timetable integration
- Accessibility-optimized routing (wheelchair constraints)
- Visual graph editing in admin UI
- Custom-built CRUD forms for spatial entities (use QGIS + PostGIS instead)

## 5. Core Value Proposition

- Fast bilingual search (Vietnamese + English) for rooms, departments, offices, and facilities.
- Unified route guidance: outdoor path + indoor floor path.
- Reliable offline kiosk for on-campus users.
- Public online web access for remote users.
- Includes full extracted campus map baseline and all extracted buildings for PoC initialization.
- Expandable architecture for multi-building, multi-kiosk scale.

## 6. MVP Scope (PoC v1)

In scope:

- Fixed kiosk start point.
- Search by classroom code, department, office, and facility type.
- Partial-match search results with relevance ordering.
- Outdoor routing from origin to building entrance.
- Indoor routing from entrance to room/facility.
- Route visualization on campus/floor maps.
- Second-layer map support for all discovered building floors in baseline data.
- Directus-based admin panel for metadata editing, import/export orchestration, and dataset operations.
- Dataset versioning + startup/periodic LAN sync checks to kiosk.
- Full extracted map dataset from `data/hustmap/raw/latest` promoted as PoC baseline source.
- Public web app (read-only) with search, map, destination detail, and route preview.

Out of scope:

- Voice search
- Personalized user accounts
- Real-time crowd/traffic guidance
- Student schedule integration
- Accessibility routing
- Advanced multi-kiosk sync orchestration

## 7. Key User Journeys

Journey A: Kiosk user finds a classroom

1. User opens kiosk home screen.
2. User searches classroom code.
3. System shows top match and alternatives.
4. User selects destination.
5. System renders outdoor then indoor route.

Journey B: Public web user plans visit

1. User opens public web app.
2. User searches room/office/facility.
3. User selects destination.
4. System renders route preview and destination detail.

Journey C: Admin updates spatial data

1. Admin edits spatial data (nodes, edges, geometries) in QGIS connected to PostGIS.
2. Admin exports a MapBundle (GeoJSON/GeoPackage) or edits directly in PostGIS.
3. Admin opens Directus panel to trigger import pipeline and review validation results.
4. Admin publishes new dataset version via Directus.
5. Kiosk syncs and replaces local dataset safely.

Journey D: Admin updates metadata

1. Admin logs into Directus.
2. Admin edits bilingual labels, room metadata, facility types, or settings via auto-generated forms.
3. Changes are saved directly to PostgreSQL.
4. Admin triggers dataset rebuild and publish.

## 8. Success Metrics (PoC)

Kiosk metrics:

- `<= 10 seconds` from first interaction to valid route for known queries.
- Search latency `p95 <= 500ms` on kiosk hardware.
- Route computation latency `p95 <= 1s`.
- Crash-free kiosk sessions `>= 99.5%`.

Public web metrics:

- Core Web Vitals at p75: `LCP <= 2.5s`, `INP <= 200ms`, `CLS <= 0.1`.
- Read-only API latency `p95 <= 600ms` under expected PoC load.
- Public web uptime target during pilot: `>= 99.0%`.

Operational metrics:

- Admin can publish dataset update without developer intervention.
- Kiosk remains functional when LAN/backend is unavailable.

## 9. Constraints and Assumptions

- Kiosk hardware is Android tablet-class with touch input.
- Kiosk location is fixed and preconfigured.
- Kiosk runtime must not depend on public internet.
- Public web version requires internet and HTTPS.
- Admin write endpoints are not publicly exposed.
- Deployment model is fully self-hosted for PoC.
- Current deployment stage is local-only hosting for testing (`localhost`/LAN), before internet exposure.
- Campus/floor maps and graph data are curated manually by admins.
- Bilingual UI strings are managed explicitly; automatic translation fallback is not used in PoC.
- OpenStreetMap-derived sources require proper attribution/licensing compliance.
- `hustmap.com` can be used as seed/reference input only, not authoritative source of truth.

## 10. High-Level Solution

Kiosk app:

- UI optimized for kiosk touch usage.
- Local SQLite dataset.
- Map rendering module.
- Graph pathfinding engine (A\* with weighted edges).
- Sync policy: startup check + periodic metadata checks + versioned dataset update.

Public web app:

- Internet-facing read-only map/search/routing UI.
- Shared destination and map data contracts with kiosk.
- Bilingual UI toggle with Vietnamese default.
- No automatic translation fallback for missing labels; missing translation is a content QA defect.

Backend:

- FastAPI services.
- PostgreSQL + PostGIS authoritative data store.
- Directus (self-hosted) as admin interface for metadata editing, import/export orchestration, dataset operations, sync monitoring, and settings management.
- QGIS + PostGIS for spatial data editing (nodes, edges, building geometries, floor maps).
- Dataset export/versioning pipeline.
- Public read-only API surface separated from admin/write surface.
- Self-hosted reverse proxy/cache layer for static and map assets.

## 11. Major Risks

- Indoor map digitization quality may reduce routing accuracy.
- Incorrect graph modeling can produce invalid paths.
- Large map assets may degrade rendering performance.
- Unsafe sync replacement can corrupt kiosk local data.
- Public API abuse/scraping can degrade service without rate limits/caching.
- Third-party reference data may be incomplete/outdated and must be verified.
- Third-party images/data may carry licensing constraints.

## 12. Confirmed Product Decisions (2026-02-27)

- Public online web version is required in addition to kiosk.
- Search ranking prioritizes exact room code matches, then partial/text matches.
- Admin authentication for PoC is local-account first.
- Full extracted map from HUSTMAP snapshot is included as PoC baseline map data.
- Baseline includes all extracted buildings and associated rooms from latest snapshot (`69` buildings, `934` rooms in current extraction).
- Baseline includes all discovered floors for each extracted building (from source floor metadata).
- Runtime UI for all channels is bilingual (Vietnamese + English).
- No automatic translation fallback is allowed in PoC runtime.
- Deployment is fully self-hosted.
- Current testing deployment is local-only; public internet exposure is deferred until after local validation.
- Kiosk sync behavior for PoC: admin publish + automatic metadata check at app startup and every 6 hours.
- Spatial data editing uses QGIS + PostGIS; admin operations panel uses Directus (self-hosted) on existing PostgreSQL schema.
- Custom admin-web frontend is replaced by Directus; no custom CRUD UI is built for PoC.
- If no route exists, UI shows a clear error state (no nearest-landmark fallback in PoC).
- Public API traffic controls stay simple for PoC (`60 req/min/IP` baseline + proxy caching).
- Team execution is lean and AI-agent-assisted, so implementation prioritizes simplicity and low operational overhead.
- Documentation stays fully English.
- Second-layer map planning is required for building-specific floor maps.

## 13. Open Product Decisions

- Which self-hosted domain names should be used for public and admin endpoints when internet exposure starts?
- What pilot duration and success threshold define PoC completion?
