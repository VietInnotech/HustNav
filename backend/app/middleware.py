"""Simple in-memory rate limiter middleware for public API.

Implements FR-10 baseline requirement: 60 requests/minute/IP for PoC.
Uses a sliding-window counter per IP. No external dependencies (Redis, etc.).

For production beyond PoC, replace with nginx-level or Redis-backed limiter.
"""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Token-bucket rate limiter per client IP.

    Args:
        app: ASGI application.
        rate_limit: Maximum requests per window.
        window_seconds: Window size in seconds.
        path_prefix: Only apply to paths starting with this prefix.
    """

    def __init__(
        self,
        app: Callable,
        rate_limit: int = 60,
        window_seconds: int = 60,
        path_prefix: str = "/api/",
    ) -> None:
        super().__init__(app)
        self.rate_limit = rate_limit
        self.window_seconds = window_seconds
        self.path_prefix = path_prefix
        # {ip: [(timestamp, ...)]}, pruned on access
        self._buckets: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Only rate-limit public API routes
        if not request.url.path.startswith(self.path_prefix):
            return await call_next(request)

        client_ip = _get_client_ip(request)
        now = time.monotonic()
        cutoff = now - self.window_seconds

        # Prune expired entries
        bucket = self._buckets[client_ip]
        self._buckets[client_ip] = bucket = [t for t in bucket if t > cutoff]

        if len(bucket) >= self.rate_limit:
            retry_after = int(self.window_seconds - (now - bucket[0])) + 1
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please try again later.",
                    "retry_after": retry_after,
                },
                headers={"Retry-After": str(retry_after)},
            )

        bucket.append(now)
        return await call_next(request)


def _get_client_ip(request: Request) -> str:
    """Extract client IP, preferring X-Forwarded-For (behind proxy)."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
