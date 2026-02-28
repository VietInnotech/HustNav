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
2. Run backend:
   ```bash
   make backend-run
   ```
3. Run web app:
   ```bash
   cd web-app && bun run dev
   ```
4. Start Directus admin panel (via Docker Compose):
   ```bash
   docker compose -f infra/compose/docker-compose.poc.yml up directus
   ```
5. Run full checks before pushing:
   ```bash
   make check
   ```

## PoC Baseline

- Full extracted map baseline from `data/hustmap/raw/latest`
- Current snapshot baseline includes `69` buildings and `934` rooms
- Current deployment/testing stage is local-only (`localhost`/LAN)

## GitHub Publish

- See `docs/ops/github-publish.md` for initialize/commit/push workflow.
- CI is defined in `.github/workflows/ci.yml`.

## Status

Phase A (Data & Routing Foundation), Phase E (Public Read-Only API), and Phase F (Public Web App) are substantially complete.

Backend provides **9** public read-only endpoints (`/api/v1/buildings`, `/api/v1/rooms`,
`/api/v1/facilities`, `/api/v1/search`, `/api/v1/route`, `/api/v1/datasets/current`)
with Dijkstra routing and bilingual search. Rate limiting (60 req/min/IP) and
`APP_MODE`-gated route exposure are active.

Web app provides the full **search → select → route** flow with MapLibre GL JS map,
bilingual Vietnamese/English UI (Invariant 3/4), and Dockerized production build.

**138** backend + **3** web automated tests passing. See `docs/README.md` for full delivery status.
