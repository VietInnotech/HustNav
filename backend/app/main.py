"""HustNav FastAPI application factory.

Supports two APP_MODE values (set via environment):
  - "public"  : read-only surface; no admin routes exposed (Invariant 7).
  - "private" : full surface including admin routes behind JWT auth (Invariant 6).

When APP_MODE is unset (local dev), both surfaces are included.
"""

from __future__ import annotations

import os
from collections.abc import Iterable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.env import load_project_env
from backend.app.middleware import CacheHeaderMiddleware, RateLimitMiddleware
from backend.app.routers import admin, health, public, sync

load_project_env()


def _normalize_origins(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def create_app(
    allowed_origins: Iterable[str] | None = None,
    *,
    app_mode: str | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    Args:
        allowed_origins: Explicit CORS origins (overrides CORS_ORIGINS env var).
        app_mode: "public" | "private" | None. Defaults to APP_MODE env var.
    """
    mode = (app_mode or os.getenv("APP_MODE", "")).lower()

    app = FastAPI(
        title="HustNav Backend",
        version="0.1.0",
        description="PoC backend for admin/private and public read-only surfaces.",
    )

    # CORS — public surface only needs GET; private adds write methods.
    origins = (
        list(allowed_origins)
        if allowed_origins is not None
        else _normalize_origins(os.getenv("CORS_ORIGINS"))
    )
    if origins:
        allowed_methods = ["GET", "OPTIONS"]
        if mode != "public":
            allowed_methods += ["POST", "PATCH", "DELETE"]
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=mode != "public",
            allow_methods=allowed_methods,
            allow_headers=["*"],
        )

    # Rate limiting for public API surface (FR-10: 60 req/min/IP).
    if mode == "public":
        rate_limit = int(os.getenv("RATE_LIMIT_RPM", "60"))
        app.add_middleware(
            RateLimitMiddleware,
            rate_limit=rate_limit,
            window_seconds=60,
            path_prefix="/api/",
        )

    # Cache headers for stable entity endpoints (FR-10 caching).
    cache_max_age = int(os.getenv("CACHE_STABLE_MAX_AGE", "300"))
    app.add_middleware(CacheHeaderMiddleware, stable_max_age=cache_max_age)

    # Always include health/meta routes.
    app.include_router(health.router)

    # Public read-only API is included in all modes (Invariant 7).
    app.include_router(public.router)

    # Include private admin/sync routes only when NOT explicitly public.
    if mode != "public":
        app.include_router(admin.router)
        app.include_router(sync.router)

    return app


app = create_app()
