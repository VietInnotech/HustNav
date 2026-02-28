from __future__ import annotations

import os
from collections.abc import Iterable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def _normalize_origins(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def create_app(allowed_origins: Iterable[str] | None = None) -> FastAPI:
    app = FastAPI(
        title="HustNav Backend",
        version="0.1.0",
        description="PoC backend scaffold for admin/private and public read-only surfaces.",
    )

    origins = list(allowed_origins) if allowed_origins is not None else _normalize_origins(os.getenv("CORS_ORIGINS"))
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
            allow_headers=["*"],
        )

    @app.get("/healthz", tags=["health"])
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["health"])
    def readyz() -> dict[str, str]:
        # Placeholder until database and dataset readiness checks are wired.
        return {"status": "ready"}

    @app.get("/", tags=["meta"])
    def root() -> dict[str, str]:
        return {"service": "hustnav-backend", "status": "running"}

    return app


app = create_app()
