# Local Setup and Build

## Prerequisites
- `uv` (Python environment and dependency manager)
- `Python 3.12+`
- `bun` (for `web-app` and `admin-web`)
- `make`

## Bootstrap
From repo root:

```bash
make setup
```

This will:
- create `.venv`
- install Python dependencies
- install Bun dependencies in `web-app` and `admin-web`

## Run Services
Backend (FastAPI dev server):

```bash
make backend-run
```

Public web app:

```bash
cd web-app
bun run dev
```

Admin web app:

```bash
cd admin-web
bun run dev
```

## Validation Before Push
Run all tests and builds:

```bash
make check
```

## Data Utilities
Refresh external snapshot:

```bash
uv run --python .venv/bin/python ./scripts/fetch_hustmap_snapshot.py
uv run --python .venv/bin/python ./scripts/promote_hustmap_seed.py
```
