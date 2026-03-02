"""Database connection and session management.

Engine and session factory are created lazily on first use so that
module-level imports don't fail in test environments or tools that
never actually need a real database connection.
"""

from __future__ import annotations

import os

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.env import load_project_env

_engine: Engine | None = None
_session_factory: sessionmaker | None = None


def _get_database_url() -> str:
    """Resolve and normalize the database URL from environment."""
    load_project_env()
    raw = os.getenv("DATABASE_URL", "")
    if not raw:
        raise RuntimeError(
            "DATABASE_URL environment variable is not set. "
            "Set it in .env or pass it directly (see .env.example)."
        )
    # Ensure psycopg3 dialect even if env var uses plain postgresql://
    if raw.startswith("postgresql://"):
        raw = raw.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw


def _get_engine() -> Engine:
    """Return the shared engine, creating it on first call."""
    global _engine
    if _engine is None:
        _engine = create_engine(_get_database_url(), echo=False, pool_pre_ping=True)
    return _engine


def _get_session_factory() -> sessionmaker:
    """Return the shared session factory, creating it on first call."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=_get_engine())
    return _session_factory


class _SessionLocalProxy:
    """Proxy that behaves like sessionmaker but initializes lazily.

    Allows ``SessionLocal()`` call syntax while deferring engine
    creation until the first session is actually requested.
    """

    def __call__(self, **kw) -> Session:  # type: ignore[override]
        return _get_session_factory()(**kw)

    def __getattr__(self, name: str):
        return getattr(_get_session_factory(), name)


SessionLocal = _SessionLocalProxy()


def get_session() -> Session:
    """Return a new DB session (caller must close)."""
    return SessionLocal()
