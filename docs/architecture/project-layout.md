# Project Layout

## Top-Level Structure

- `android-app/`: offline-first kiosk client (bilingual UI)
- `web-app/`: public read-only web app (bilingual UI)
- `backend/`: private + public API services and dataset/sync orchestration
- `infra/`: self-hosted deployment scaffolding (compose, nginx, Directus config)
- `data/`: raw snapshots, promoted seeds, generated datasets
- `docs/`: product, architecture, and operations documentation
- `scripts/`: data and tooling automation scripts

Admin panel: **Directus** (self-hosted) on existing PostgreSQL schema.
Spatial editing: **QGIS** connected to PostGIS.
The `admin-web/` directory is deprecated and will be removed.

## Key Backend Files

```
backend/
  app/
    db.py                 SQLAlchemy engine + psycopg3 session factory
    main.py               FastAPI app factory (public/private mode toggle)
    schemas.py            Pydantic v2 request/response schemas
    auth.py               JWT authentication helpers
    dependencies.py       FastAPI dependency injection (DB session, auth)
    models/
      base.py             DeclarativeBase + TimestampMixin
      building.py
      floor.py
      room.py
      facility.py
      node.py             GraphType enum (OUTDOOR, ENTRANCE, HALLWAY, ROOM,
                          VERTICAL_TRANSIT, KIOSK, PARKING)
      edge.py
      data_version.py
    routers/
      health.py           Health/readiness endpoint
      admin.py            Admin-only endpoints (auth-required)
      public.py           Public read-only endpoints (entities, geojson overlays,
                          search, nearest-node, route, dataset manifest)
      sync.py             Private kiosk sync endpoints (`/sync/latest`, package stream)
    services/
      __init__.py
      routing.py          Dijkstra shortest-path + route segmentation
      search.py           Bilingual ILIKE search with relevance scoring
    map_ingest/
      base_adapter.py     ABC for source adapters
      hustmap_adapter.py  Hustmap snapshot adapter
      custom_geojson_adapter.py  MapBundle v1 adapter
      import_pipeline.py  Staged full-rebuild import orchestrator
  alembic/
    env.py                DATABASE_URL override + psycopg3 dialect fix
    versions/             Migration scripts
  tests/
    conftest.py           In-memory SQLite engine + small_campus fixture
    test_models.py        ORM constraint tests
    test_graph_generator.py   tile_to_lonlat / haversine unit tests
    test_graph_validation.py  Connectivity, orphan, coverage, weight checks
    test_routing_basic.py     Dijkstra routing on fixture graph
    test_health.py            FastAPI health endpoint tests
    test_admin_auth.py        Admin auth / JWT tests
    test_map_ingest.py        Adapter + import pipeline tests
    test_mapbundle_validation.py  MapBundle schema validation tests
    test_public_api.py        Public API endpoint integration tests (33 tests)
    test_geojson_endpoints.py GeoJSON overlay endpoint contract tests
    test_sync_api.py          Private sync endpoint tests (manifest ETag + package)
    test_routing_service.py   Routing service unit tests (8 tests)
    test_search_service.py    Search service unit tests (12 tests)
```

## Key Scripts

```
scripts/
  import_mapbundle.py     Import map data via adapter pipeline (hustmap or custom)
  generate_nav_graph.py   Extract tile-based outdoor graph + indoor star topology
  validate_graph.py       8-check structural validator (connectivity, orphans …)
  build_dataset.py        Export versioned JSON bundle + manifest.json + checksum
  fetch_hustmap_snapshot.py   Download fresh raw snapshot from hustmap
  promote_hustmap_seed.py     Promote snapshot to canonical seed
  publish_dataset.py      Atomic dataset publish with symlink swap + rollback
  package_map_assets.py   Package vector tiles into PMTiles
  export_mapbundle.py     Export DB state as MapBundle v1
  validate_mapbundle.py   Validate MapBundle v1 directory structure
```

## Data Paths

- Raw extracted map snapshots: `data/hustmap/raw/<tag>`
- Latest snapshot pointer: `data/hustmap/raw/latest`
- Promoted full-map seed baseline: `data/seed/hustmap_full_map`
- Generated kiosk datasets: `data/datasets/<version>/`
  - `manifest.json` — version, checksum, counts, created_at
  - `entities/buildings.json`, `floors.json`, `rooms.json`, `facilities.json`
  - `graph/nodes.json`, `edges.json`
- Vector tile source for graph: `data/hustmap/raw/latest/map/tiles/map26maptiler/16/_/_

## Infra Files

```
infra/
  compose/
    docker-compose.dev.yml    Dev PostgreSQL 18 on :5432
    docker-compose.poc.yml    Full PoC stack (backend + DB + nginx)
  nginx/nginx.conf            Reverse proxy / CORS / cache config
  scripts/init-pg.sql         pg_trgm extension bootstrap
```

## Environment Plan

- Local/dev: `.venv` + local compose stack (current testing target)
- Staging: self-hosted private/public split
- Production: self-hosted private/public split with HTTPS and backup

## Team Execution Notes

- Keep modules independently testable to support lean team parallelism.
- Prefer AI-agent-automatable tasks (schema generation, API scaffolds, test generation) with human review at boundaries.
- Keep localization explicit in source data; do not add runtime auto-translation fallback.
