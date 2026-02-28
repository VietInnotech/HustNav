# backend

FastAPI backend for admin data management and dataset export/sync.

## Current Scaffold
- `backend/app/main.py`: app factory + health endpoints
- `backend/tests/test_health.py`: baseline backend tests

## Local Commands
Run backend:

```bash
make backend-run
```

Run backend tests:

```bash
make backend-test
```

Planned responsibilities:
- Admin authentication (local accounts for PoC)
- CRUD endpoints for buildings/rooms/facilities/nodes/edges
- Dataset versioning and bundle export
- Kiosk sync endpoints (startup + periodic metadata checks)
- Public read-only endpoints for web search/map/route preview

Boundary rule:
- Admin/write endpoints are private.
- Public endpoints are read-only and internet-facing.
