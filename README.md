# HustNav

Campus navigation platform for HUST with two user channels:

- Offline-first Android kiosk
- Online public web map
- Bilingual runtime UI (Vietnamese + English)
- No runtime auto-translation fallback

## Repository Layout

- `android-app/`: Android kiosk client (bilingual UI, offline-first)
- `web-app/`: Public web client (internet-facing, read-only)
- `backend/`: FastAPI services and sync/export endpoints
- `infra/`: self-hosted deployment configs (reverse proxy, compose, Directus)
- `data/`: seed datasets, snapshots, and generated bundles
- `docs/`: architecture and operations docs
- `scripts/`: automation and data ingestion scripts

## Admin Panel

- **Directus** (self-hosted) serves as the admin operations panel.
- **QGIS** + PostGIS is used for spatial data editing (nodes, edges, geometries).
- No custom admin-web frontend is built.

## Core Product Docs

- `Brief.md`
- `PRD.md`
- `AGENTS.md`
- `PLANS.md`

## Local Setup

1. Bootstrap all dependencies:
   ```bash
   make setup
   ```
2. Start local PostgreSQL + apply migrations:
   ```bash
   make db-up
   make db-migrate
   ```
3. Run backend:
   ```bash
   make backend-run
   ```
4. Run web app:
   ```bash
   cd web-app && bun run dev
   ```
5. Start Directus admin panel (via Docker Compose):
   ```bash
   docker compose -f infra/compose/docker-compose.poc.yml up directus
   ```
6. Run full checks before pushing:
   ```bash
   make check
   ```

If backend requests return `500`, check these first:
- `.env` has a valid `DATABASE_URL`
- PostgreSQL container is up (`make db-up`)
- migrations are applied (`make db-migrate`)

## PoC Baseline

- Full extracted map baseline from `data/hustmap/raw/latest`
- Current snapshot baseline includes `69` buildings and `934` rooms
- Current deployment/testing stage is local-only (`localhost`/LAN)

## GitHub Publish

- See `docs/ops/github-publish.md` for initialize/commit/push workflow.
- CI is defined in `.github/workflows/ci.yml`.

## Status

Phase A (Data & Routing Foundation), Phase E (Public Read-Only API), and Phase F (Public Web App) are substantially complete.

Backend provides read-only public APIs for entities, map overlays, search, routing,
nearest-node lookup, and dataset manifest (`/api/v1/*`), plus private admin/sync APIs
behind `APP_MODE`/topology boundaries.

Web app provides full **search → select → route** flow with MapLibre GL JS map,
floor overlays, bilingual Vietnamese/English UI (Invariant 3/4), and Dockerized build.

Android kiosk module now includes a Kotlin/Compose scaffold with local SQLite runtime,
weighted A* routing, and startup/periodic sync manager/worker.

**199** backend tests + **39** web tests are passing. See `docs/README.md` for full delivery status.
