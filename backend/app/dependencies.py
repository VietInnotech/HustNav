"""FastAPI dependency injection providers.

Following FastAPI best practices: session management via Depends(),
abstracting DB access from route handlers.
Reference: https://fastapi.tiangolo.com/tutorial/dependencies/
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy.orm import Session

from backend.app.db import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Yield a DB session and ensure it is closed after the request.

    Usage in route handlers:
        @router.get("/example")
        def example(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
