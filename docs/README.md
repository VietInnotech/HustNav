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

| Phase                               | Status                     | Notes                                                          |
| ----------------------------------- | -------------------------- | -------------------------------------------------------------- |
| Phase A — Data & Routing Foundation | **Complete**               | Schema, seed, graph, validator, tests, dataset export all done |
| Phase B — Private Backend & Admin   | Not started                |                                                                |
| Phase C — Kiosk Offline Navigation  | Not started                |                                                                |
| Phase D — Sync Hardening & Ops      | Not started                |                                                                |
| Phase E — Public Read-Only API      | **Substantially complete** | 9 endpoints, search + routing services, schemas, tests         |
| Phase F — Public Web App            | Not started                |                                                                |
| Phase G — Pilot Hardening           | Not started                |                                                                |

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
- Rate-limit and CORS policies not yet active (deferred to deployment hardening)
- **138** automated tests passing (~5 s), SQLite in-memory fixtures
