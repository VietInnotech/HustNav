"""Health and meta endpoints.

These are public, unauthenticated endpoints used for liveness/readiness
probes and service identification.
"""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.schemas import HealthResponse, ServiceInfoResponse

router = APIRouter(tags=["health"])


@router.get("/healthz", response_model=HealthResponse)
def healthz() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/readyz", response_model=HealthResponse)
def readyz() -> HealthResponse:
    # Placeholder until database and dataset readiness checks are wired.
    return HealthResponse(status="ready")


@router.get("/", response_model=ServiceInfoResponse, tags=["meta"])
def root() -> ServiceInfoResponse:
    return ServiceInfoResponse(service="hustnav-backend", status="running")
