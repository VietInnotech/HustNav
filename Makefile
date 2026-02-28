PYTHON ?= .venv/bin/python

.PHONY: help setup backend-test backend-run web-install web-build web-test admin-install admin-build admin-test check

help:
	@echo "Targets:"
	@echo "  setup        - create uv venv + install Python deps + install Bun deps"
	@echo "  backend-test - run backend tests"
	@echo "  backend-run  - run backend dev server"
	@echo "  web-install  - install web-app deps with bun"
	@echo "  web-build    - build web-app"
	@echo "  web-test     - test web-app"
	@echo "  admin-install- install admin-web deps with bun"
	@echo "  admin-build  - build admin-web"
	@echo "  admin-test   - test admin-web"
	@echo "  check        - run all tests/build checks"

setup:
	@if [ ! -d .venv ]; then uv venv .venv; fi
	uv sync --python $(PYTHON)
	cd web-app && bun install
	cd admin-web && bun install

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

admin-install:
	cd admin-web && bun install

admin-build:
	cd admin-web && bun run build

admin-test:
	cd admin-web && bun run test

check: backend-test web-test admin-test web-build admin-build
