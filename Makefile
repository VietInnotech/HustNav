PYTHON ?= .venv/bin/python
DEV_COMPOSE := docker compose -f infra/compose/docker-compose.dev.yml -p hustnav-dev

.PHONY: help setup backend-test backend-run web-install web-build web-test check \
        db-up db-down db-reset db-migrate db-downgrade seed-ingest graph-generate graph-validate dataset-build phase-a phase-a-test \
        map-validate-source map-import-custom map-import-hustmap map-build map-package map-publish map-rollback directus-up directus-down \
        floor-placeholders floor-assets-qa kiosk-sqlite kiosk-package map-sync-assets map-extract-basemap

help:
	@echo "Targets:"
	@echo "  setup           - create uv venv + install Python deps + install Bun deps"
	@echo "  backend-test    - run backend tests"
	@echo "  backend-run     - run backend dev server"
	@echo "  web-install     - install web-app deps with bun"
	@echo "  web-build       - build web-app"
	@echo "  web-test        - test web-app"
	@echo "  directus-up     - start Directus admin panel (Docker)"
	@echo "  directus-down   - stop Directus admin panel"
	@echo "  check           - run all tests/build checks"
	@echo ""
	@echo "  db-up           - start dev PostgreSQL"
	@echo "  db-down         - stop dev PostgreSQL"
	@echo "  db-reset        - destroy and recreate dev DB"
	@echo "  db-migrate      - run Alembic migrations"
	@echo "  db-downgrade    - rollback last Alembic migration"
	@echo "  seed-ingest     - ingest hustmap seed via adapter pipeline"
	@echo "  graph-generate  - generate navigation graph"
	@echo "  graph-validate  - validate graph integrity"
	@echo "  dataset-build   - build kiosk dataset package"
	@echo "  phase-a         - run full Phase A pipeline"
	@echo "  phase-a-test    - run Phase A test suite"
	@echo ""
	@echo "  Map Pipeline (v2):"
	@echo "  map-validate-source  - validate a MapBundle v1 directory (BUNDLE=path)"
	@echo "  map-import-custom    - import custom MapBundle (BUNDLE=path)"
	@echo "  map-import-hustmap   - import hustmap snapshot (SNAPSHOT=path-or-latest)"
	@echo "  map-build            - full pipeline: import -> graph -> validate -> export (VERSION=tag)"
	@echo "  map-package          - package map assets into PMTiles (VERSION=tag)"
	@echo "  map-sync-assets      - fetch self-hosted Protomaps fonts/sprites into web-app/public"
	@echo "  map-publish          - publish dataset version as current (VERSION=tag)"
	@echo "  map-rollback         - rollback current to last-known-good"
	@echo "  map-extract-basemap  - extract Protomaps basemap for HUST region"
	@echo "  floor-placeholders   - generate placeholder floor assets + backfill metadata"
	@echo "  floor-assets-qa      - validate floor asset metadata/files in dataset (DATASET=path)"
	@echo "  kiosk-sqlite         - export kiosk sqlite (OUTPUT=path)"
	@echo "  kiosk-package        - build kiosk package zip for dataset version (VERSION=tag)"

setup:
	@if [ ! -d .venv ]; then uv venv .venv; fi
	uv sync --python $(PYTHON)
	cd web-app && bun install

backend-test:
	PYTHONPATH=. uv run --python $(PYTHON) pytest backend/tests

backend-run:
	PYTHONPATH=. uv run --python $(PYTHON) uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000

web-install:
	cd web-app && bun install

web-build:
	cd web-app && bun run build

web-test:
	cd web-app && bun run test

directus-up:
	$(DEV_COMPOSE) up -d directus
	@echo "Directus admin panel starting at http://admin.hustnav.local (or localhost:8055)"

directus-down:
	$(DEV_COMPOSE) stop directus

check: backend-test web-test web-build

# ---------- Database ----------
db-up:
	$(DEV_COMPOSE) up -d postgres
	@echo "Waiting for PostgreSQL…"
	@until $(DEV_COMPOSE) exec postgres pg_isready -U hustnav > /dev/null 2>&1; do sleep 1; done
	@echo "PostgreSQL is ready."

db-down:
	$(DEV_COMPOSE) down

db-reset:
	$(DEV_COMPOSE) down -v
	$(MAKE) db-up

db-migrate:
	PYTHONPATH=. uv run --python $(PYTHON) alembic -c backend/alembic.ini upgrade head

db-downgrade:
	PYTHONPATH=. uv run --python $(PYTHON) alembic -c backend/alembic.ini downgrade -1

# ---------- Phase A Pipeline ----------
seed-ingest: db-migrate
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/import_mapbundle.py $(SNAPSHOT) --adapter hustmap

graph-generate:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/generate_nav_graph.py

graph-validate:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/validate_graph.py

dataset-build:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/build_dataset.py --version $(VERSION) \
		$(if $(SOURCE_PROVIDER),--source-provider $(SOURCE_PROVIDER),) \
		$(if $(SOURCE_VERSION),--source-version $(SOURCE_VERSION),) \
		$(if $(ARTIFACTS_FILE),--artifacts-file $(ARTIFACTS_FILE),)

phase-a: seed-ingest graph-generate graph-validate dataset-build
	@echo "Phase A pipeline complete."

phase-a-test:
	PYTHONPATH=. uv run --python $(PYTHON) pytest backend/tests -v

# ---------- Map Pipeline v2 ----------
BUNDLE ?=
SNAPSHOT ?= data/hustmap/raw/latest
VERSION ?= $(shell date -u +%Y%m%dT%H%M%SZ)
MAP_OUTPUT_DIR ?= data/maps/$(VERSION)
ARTIFACTS_FILE ?= $(MAP_OUTPUT_DIR)/artifacts.json

map-validate-source:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/validate_mapbundle.py $(BUNDLE)

map-import-custom: db-migrate
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/validate_mapbundle.py $(BUNDLE)
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/import_mapbundle.py $(BUNDLE) --adapter custom

map-import-hustmap: db-migrate
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/import_mapbundle.py $(SNAPSHOT) --adapter hustmap

map-build: db-migrate
	@if [ -z "$(BUNDLE)" ] && [ -z "$(SNAPSHOT)" ]; then \
		echo "Specify BUNDLE=<path> or SNAPSHOT=<path>"; exit 1; \
	fi
	@if [ -n "$(BUNDLE)" ] && [ "$(BUNDLE)" != "" ]; then \
		$(MAKE) map-import-custom BUNDLE=$(BUNDLE); \
		SOURCE_PROVIDER=custom; \
		SOURCE_VERSION=$$(basename "$(BUNDLE)"); \
	else \
		$(MAKE) map-import-hustmap SNAPSHOT=$(SNAPSHOT); \
		SOURCE_PROVIDER=hustmap; \
		SOURCE_VERSION=$$(basename "$(SNAPSHOT)"); \
	fi; \
	$(MAKE) graph-generate; \
	$(MAKE) graph-validate; \
	$(MAKE) floor-placeholders; \
	$(MAKE) map-sync-assets; \
	$(MAKE) map-package VERSION=$(VERSION) MAP_OUTPUT_DIR=$(MAP_OUTPUT_DIR); \
	$(MAKE) dataset-build VERSION=$(VERSION) SOURCE_PROVIDER=$$SOURCE_PROVIDER SOURCE_VERSION=$$SOURCE_VERSION ARTIFACTS_FILE=$(ARTIFACTS_FILE); \
	$(MAKE) kiosk-package VERSION=$(VERSION); \
	$(MAKE) floor-assets-qa DATASET=data/datasets/$(VERSION); \
	echo "Map build complete: $(VERSION)"

map-export-bundle:
	@if [ -z "$(EXPORT_DIR)" ]; then \
		echo "Specify EXPORT_DIR=<path> (e.g. data/bundles/campus-v1)"; exit 1; \
	fi
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/export_mapbundle.py $(EXPORT_DIR) $(if $(BUNDLE_NAME),--name "$(BUNDLE_NAME)",)

map-package:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/package_map_assets.py --version $(VERSION) --output $(MAP_OUTPUT_DIR)

map-sync-assets:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/fetch_protomaps_assets.py

map-publish:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/publish_dataset.py data/datasets/$(VERSION)

map-rollback:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/publish_dataset.py --rollback

floor-placeholders:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/generate_floor_placeholders.py

floor-assets-qa:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/qa_floor_assets.py --dataset $(DATASET)

kiosk-sqlite:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/export_kiosk_sqlite.py --output $(OUTPUT)

kiosk-package:
	PYTHONPATH=. uv run --python $(PYTHON) python scripts/build_kiosk_package.py --version $(VERSION)

# ---------- Basemap ----------
# HUST campus bbox with ~5km padding for context
BASEMAP_BBOX ?= 105.78,20.96,105.91,21.06
BASEMAP_MAXZOOM ?= 15
BASEMAP_SOURCE ?= https://build.protomaps.com/20260228.pmtiles
BASEMAP_OUTPUT ?= web-app/public/tiles/basemap.pmtiles

map-extract-basemap:
	@command -v pmtiles >/dev/null 2>&1 || { echo "pmtiles CLI not found. Install: https://github.com/protomaps/go-pmtiles/releases"; exit 1; }
	@mkdir -p $(dir $(BASEMAP_OUTPUT))
	pmtiles extract $(BASEMAP_SOURCE) $(BASEMAP_OUTPUT) \
		--bbox=$(BASEMAP_BBOX) --maxzoom=$(BASEMAP_MAXZOOM)
	@echo "Basemap extracted to $(BASEMAP_OUTPUT)"
