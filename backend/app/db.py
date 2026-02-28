"""Database connection and session management."""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

_raw_url = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://hustnav:hustnav@localhost:5432/hustnav",
)
# Ensure psycopg3 dialect even if env var uses plain postgresql://
DATABASE_URL = _raw_url.replace("postgresql://", "postgresql+psycopg://", 1) if _raw_url.startswith("postgresql://") else _raw_url

engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)


def get_session() -> Session:
    """Return a new DB session (caller must close)."""
    return SessionLocal()
