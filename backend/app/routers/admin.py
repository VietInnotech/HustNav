"""Admin-only endpoints (protected by JWT auth).

All routes here require a valid admin Bearer token.
Enforces AGENTS.md invariant 6: "Admin surfaces require authentication."
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.app.auth import require_admin

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


@router.get("/ping")
def admin_ping(admin: str = Depends(require_admin)) -> dict[str, str]:
    """Simple authenticated ping for admin health verification."""
    return {"status": "ok", "admin": admin}
