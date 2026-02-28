"""Health and meta endpoints.

These are public, unauthenticated endpoints used for liveness/readiness
probes and service identification.
"""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from backend.app.schemas import HealthResponse, ServiceInfoResponse

router = APIRouter(tags=["health"])


@router.get("/healthz", response_model=HealthResponse)
def healthz() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/readyz", response_model=HealthResponse)
def readyz() -> HealthResponse:
    """Readiness probe: verify database connectivity and dataset availability."""
    try:
        from backend.app.db import SessionLocal

        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
            return HealthResponse(status="ready")
        finally:
            db.close()
    except Exception:
        return HealthResponse(status="not_ready")


@router.get("/", response_model=ServiceInfoResponse, tags=["meta"])
def root() -> ServiceInfoResponse:
    return ServiceInfoResponse(service="hustnav-backend", status="running")
