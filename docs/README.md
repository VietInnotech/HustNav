# docs

Project documentation.

- `architecture/`: design docs and diagrams
- `architecture/project-layout.md`: repository structure and ownership boundaries
- `architecture/technical-design.md`: detailed technical design (TDD)
- `architecture/overview.md`: high-level architecture, map construction flow, and proposed tech stack
- `architecture/mapping-stack.md`: standardized map ingest/build/package/publish stack and external standards
- `architecture/community-stack-research.md`: community adoption research backing stack choices
- `ops/`: deployment, sync, and runbooks
- `ops/implementation-plan.md`: phased delivery and acceptance plan
- `ops/local-setup.md`: local bootstrap and build commands
- `ops/github-publish.md`: GitHub initialization and push workflow
- `ops/sync-frequency-recommendation.md`: PoC sync cadence research and recommendation
- `architecture/public-web-research.md`: external research notes for public web rollout

Current baseline policy:

- full extracted map + all extracted buildings in seed baseline
- local-only hosting for current testing
- bilingual UI without runtime auto-translation fallback

## Delivery Status (as of 2026-03-01)

| Phase                               | Status                     | Notes                                                                                   |
| ----------------------------------- | -------------------------- | --------------------------------------------------------------------------------------- |
| Phase A — Data & Routing Foundation | **Complete**               | Schema, seed, graph, validator, tests, dataset export all done                          |
| Phase B — Private Backend & Admin   | **Substantially complete** | Directus service + admin API implemented; remaining steps are deployment/dashboard wiring |
| Phase C — Kiosk Offline Navigation  | In progress                | Android Kotlin/Compose scaffold + local SQLite/A* + sync worker added; pending device validation/map rendering hardening |
| Phase D — Sync Hardening & Ops      | In progress                | ETag manifest checks + rollback in place; kiosk-side activation path in progress         |
| Phase E — Public Read-Only API      | **Substantially complete** | 9 endpoints, search + routing services, schemas, tests                                  |
| Phase F — Public Web App            | **Substantially complete** | React 19 + MapLibre GL JS app with search→detail→route flow, bilingual i18n, Dockerized |
| Phase G — Pilot Hardening           | Not started                |                                                                                         |

### Phase A Results

- **69** buildings, **151** floors, **934** rooms, **16** parking facilities ingested
- Navigation graph: **3,068** nodes, **3,247** edges extracted from hustmap vector tiles
- Kiosk reachability: **69/69** entrances reachable from kiosk node
- 97.6% main connected component
- Dataset bundle `data/datasets/poc-v1` built with SHA-256 integrity checksum

### Phase E Results

- **9** public read-only API endpoints: buildings (list/detail), rooms (list/detail), facilities (list/detail), search, route, dataset manifest
- **Routing service**: Dijkstra shortest-path with outdoor/indoor route segmentation by floor/building
- **Search service**: Bilingual ILIKE search with relevance scoring (exact → prefix → contains)
- **14** Pydantic v2 response schemas
- Rate-limit middleware active when `APP_MODE=public` (60 req/min/IP, configurable via `RATE_LIMIT_RPM`)
- CORS active when `CORS_ORIGINS` env var is set
- **199** automated backend tests passing, SQLite in-memory fixtures

### Phase F Results

- Public web app: React 19, Vite 7, TypeScript, MapLibre GL JS 4.7.1, TanStack Query v5
- Full **search → select → route** flow (FR-09)
- Bilingual UI (Vietnamese default + English toggle, Invariant 3), no auto-translation fallback (Invariant 4)
- MapView with outdoor (green dashed) and indoor (blue solid) route overlays
- Playwright E2E scaffold added for `Search -> Select -> Route -> Floor switch` across Chromium/WebKit/Edge profiles
- Dockerized with multi-stage Bun builder + nginx:1.27-alpine server
- Self-hosted Protomaps fonts/sprites staged under `web-app/public/{fonts,sprites}`
- **39** web tests passing, production build succeeds
