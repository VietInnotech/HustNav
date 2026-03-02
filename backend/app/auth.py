"""JWT-based admin authentication middleware.

Implements AGENTS.md invariant 6: "Admin surfaces require authentication."
Uses HS256 JWT tokens validated against ADMIN_JWT_SECRET from environment.

Reference: https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.env import load_project_env

load_project_env()

_bearer_scheme = HTTPBearer(auto_error=True)

ADMIN_JWT_SECRET = os.getenv("ADMIN_JWT_SECRET", "")
ADMIN_JWT_ALGORITHM = "HS256"
ADMIN_JWT_EXPIRE_MINUTES = int(os.getenv("ADMIN_JWT_EXPIRE_MINUTES", "120"))


class AuthError(HTTPException):
    """Authentication / authorization failure."""

    def __init__(self, detail: str = "Invalid or expired token") -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


def create_admin_token(subject: str = "admin") -> str:
    """Create a signed JWT for admin access.

    Raises ValueError if ADMIN_JWT_SECRET is not configured.
    """
    if not ADMIN_JWT_SECRET:
        raise ValueError(
            "ADMIN_JWT_SECRET is not set. Configure it in .env or environment."
        )
    payload = {
        "sub": subject,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ADMIN_JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, ADMIN_JWT_SECRET, algorithm=ADMIN_JWT_ALGORITHM)


def require_admin(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer_scheme),
) -> str:
    """FastAPI dependency that validates a Bearer JWT for admin access.

    Returns the token subject on success.
    Raises 401 on missing, invalid, or expired token.

    Usage:
        @router.post("/admin/action")
        def admin_action(admin: str = Depends(require_admin)):
            ...
    """
    if not ADMIN_JWT_SECRET:
        raise AuthError("Admin authentication is not configured on this server")

    token = credentials.credentials
    try:
        payload = jwt.decode(token, ADMIN_JWT_SECRET, algorithms=[ADMIN_JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise AuthError("Token has expired")
    except jwt.InvalidTokenError:
        raise AuthError("Invalid token")

    subject: str | None = payload.get("sub")
    if not subject:
        raise AuthError("Token missing subject claim")
    return subject
