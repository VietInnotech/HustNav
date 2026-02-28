"""Tests for admin authentication and route protection.

Verifies AGENTS.md Invariant 6: Admin surfaces require authentication.
"""

from __future__ import annotations

import os
from unittest import mock

from fastapi.testclient import TestClient

from backend.app.main import create_app


def _make_private_app() -> TestClient:
    """Create a test client with private (admin) mode."""
    return TestClient(create_app(app_mode="private"))


def _make_public_app() -> TestClient:
    """Create a test client with public (read-only) mode."""
    return TestClient(create_app(app_mode="public"))


class TestAdminAuth:
    """Admin endpoint auth enforcement."""

    def test_admin_ping_requires_auth(self) -> None:
        client = _make_private_app()
        response = client.get("/admin/ping")
        assert response.status_code in (401, 403)

    @mock.patch.dict(os.environ, {"ADMIN_JWT_SECRET": "test-secret-key-for-auth-32bytes"})
    def test_admin_ping_with_valid_token(self) -> None:
        # Need to reimport to pick up patched env
        # Reload the module-level constant
        import backend.app.auth as auth_mod
        from backend.app.auth import create_admin_token

        original_secret = auth_mod.ADMIN_JWT_SECRET
        auth_mod.ADMIN_JWT_SECRET = "test-secret-key-for-auth-32bytes"

        try:
            token = create_admin_token("test-admin")
            client = _make_private_app()
            response = client.get(
                "/admin/ping",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ok"
            assert data["admin"] == "test-admin"
        finally:
            auth_mod.ADMIN_JWT_SECRET = original_secret

    def test_admin_ping_with_garbage_token(self) -> None:
        client = _make_private_app()
        response = client.get(
            "/admin/ping",
            headers={"Authorization": "Bearer garbage-token-here"},
        )
        assert response.status_code == 401


class TestAppMode:
    """APP_MODE properly controls route exposure."""

    def test_public_mode_has_no_admin_routes(self) -> None:
        client = _make_public_app()
        response = client.get("/admin/ping")
        assert response.status_code == 404, "Admin routes must not exist in public mode"

    def test_public_mode_has_health_routes(self) -> None:
        client = _make_public_app()
        assert client.get("/healthz").status_code == 200
        resp = client.get("/readyz")
        assert resp.status_code == 200
        assert resp.json()["status"] in ("ready", "not_ready")

    def test_private_mode_has_admin_routes(self) -> None:
        client = _make_private_app()
        # Should get 401 (not 404), meaning the route exists but requires auth
        response = client.get("/admin/ping")
        assert response.status_code in (401, 403)

    def test_private_mode_has_health_routes(self) -> None:
        client = _make_private_app()
        assert client.get("/healthz").status_code == 200
        resp = client.get("/readyz")
        assert resp.status_code == 200
        assert resp.json()["status"] in ("ready", "not_ready")


class TestCorsMode:
    """CORS configuration varies by app mode."""

    def test_public_mode_cors_only_allows_get(self) -> None:
        app = create_app(["http://example.com"], app_mode="public")
        client = TestClient(app)
        # GET preflight should succeed
        response = client.options(
            "/healthz",
            headers={
                "Origin": "http://example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.status_code == 200
        assert "GET" in response.headers.get("access-control-allow-methods", "")

    def test_private_mode_cors_allows_post(self) -> None:
        app = create_app(["http://admin.example.com"], app_mode="private")
        client = TestClient(app)
        response = client.options(
            "/healthz",
            headers={
                "Origin": "http://admin.example.com",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert response.status_code == 200
        assert "POST" in response.headers.get("access-control-allow-methods", "")
