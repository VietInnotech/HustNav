# Architecture Overview

## Components
- Android kiosk app (offline runtime, fixed origin)
- Public web app (internet-facing, read-only)
- Backend services (FastAPI)
- PostgreSQL (authoritative source)
- Admin web panel (form/table-first)
- Self-hosted reverse proxy/cache for public static and cacheable map assets
- Full extracted map baseline from `data/hustmap/raw/latest`
- All extracted building entities from baseline snapshot (`69` buildings currently)
- Two-layer map model: campus layer + building floor layer

## Network Planes
Private plane (LAN/VPN):
- Admin web
- Admin/write API
- Dataset export and kiosk sync endpoints
- Database

Public plane (internet):
- Public web frontend
- Public read-only API endpoints

Current testing stage:
- Local-only self-hosting (LAN/localhost); internet exposure is postponed.

## Data Flow
1. Admin edits entities in admin panel.
2. Backend validates and exports versioned dataset.
3. Kiosk checks manifest at startup and every 6 hours, then atomically updates on version mismatch.
4. Public web consumes read-only API for search/map/route preview.

## Map Construction (PoC)
1. Ingest raw baseline from `data/hustmap/raw/latest` (buildings, rooms, styles, sprites, tiles).
2. Build canonical entities in backend storage (`buildings`, `floors`, `rooms`, `nodes`, `edges`).
3. Build floor catalog from source floor metadata (building detail `total_floor` + room `floor_num`) and include all discovered floors.
4. Package map assets into two layers:
   - Campus layer: shared campus style/tiles/sprites.
   - Floor layer: per-building/per-floor map assets and metadata.
5. Export dataset bundle with manifest/checksum for kiosk activation.
6. Render route overlays on campus layer, then on selected floor layer for indoor segments.

## Proposed Tech Stack (PoC)
- Android kiosk: `Kotlin` + `Jetpack Compose` + `Room (SQLite)` + `Coroutines/Flow` + `MapLibre Native Android`.
- Backend services: `Python 3.12` + `FastAPI` + `Pydantic v2` + `SQLAlchemy 2` + `Alembic` + `psycopg`.
- Public web and admin web: `TypeScript` + `React` + `Vite` + `MapLibre GL JS` + `TanStack Query` + `React Router` + `Bun` (package manager/runtime).
- Database/search: `PostgreSQL 16` + `pg_trgm` for similarity search.
- Edge/infrastructure: `Nginx` reverse proxy/cache + `Docker Compose` for local self-hosted environments.
- Data tooling: `uv` for Python environment/tooling + repository `scripts/` for snapshot ingest and dataset packaging.
- Testing: `pytest`/`httpx` (backend), `JUnit` (Android), `Vitest` + `Playwright` (web).

## Boundary Rules
- Kiosk runtime must keep functioning without internet.
- Public API cannot mutate data.
- Admin/write endpoints stay private and authenticated.
- Runtime localization uses curated bilingual strings only (no auto-translation fallback).
