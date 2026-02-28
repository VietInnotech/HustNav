"""Tests for ETag support, cache headers, and settings endpoints.

Validates:
- FR-07  ETag / If-None-Match on /datasets/current
- FR-10  Cache-Control headers on entity endpoints
- FR-06  Settings management (kiosk origin, sync interval)
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.dependencies import get_db
from backend.app.main import create_app
from backend.app.models.data_version import DataVersion
from backend.app.models.setting import Setting


@pytest.fixture()
def client(session: Session):
    """TestClient wired to the test session via dependency override."""
    app = create_app()

    def _override_db():
        yield session

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_client(session: Session):
    """TestClient with admin JWT auth header."""
    import os

    os.environ["ADMIN_JWT_SECRET"] = "test-secret-key-for-settings-32byt"

    # Reload auth module to pick up the new secret
    import importlib

    import backend.app.auth as auth_mod

    importlib.reload(auth_mod)

    from backend.app.auth import create_admin_token

    token = create_admin_token("test-admin")
    app = create_app()

    def _override_db():
        yield session

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        c.headers["Authorization"] = f"Bearer {token}"
        yield c
    app.dependency_overrides.clear()
    os.environ.pop("ADMIN_JWT_SECRET", None)
    importlib.reload(auth_mod)


# ── ETag on /datasets/current ──────────────────────────────────


class TestDatasetManifestETag:
    """FR-07: ETag / If-None-Match conditional requests."""

    def test_returns_etag_header(self, client: TestClient, session: Session):
        """Successful response includes ETag header."""
        dv = DataVersion(
            version="v1.0.0",
            checksum="abc123",
            created_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
        )
        session.add(dv)
        session.commit()

        resp = client.get("/api/v1/datasets/current")
        assert resp.status_code == 200
        assert "etag" in resp.headers
        assert resp.headers["etag"].startswith('"')
        assert resp.headers["etag"].endswith('"')

    def test_if_none_match_304(self, client: TestClient, session: Session):
        """If-None-Match with matching ETag returns 304."""
        dv = DataVersion(
            version="v1.0.0",
            checksum="abc123",
            created_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
        )
        session.add(dv)
        session.commit()

        # Get ETag
        resp1 = client.get("/api/v1/datasets/current")
        etag = resp1.headers["etag"]

        # Conditional request
        resp2 = client.get(
            "/api/v1/datasets/current",
            headers={"If-None-Match": etag},
        )
        assert resp2.status_code == 304

    def test_if_none_match_stale_returns_200(
        self, client: TestClient, session: Session
    ):
        """If-None-Match with stale ETag returns 200 with new data."""
        dv = DataVersion(
            version="v1.0.0",
            checksum="abc123",
            created_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
        )
        session.add(dv)
        session.commit()

        resp = client.get(
            "/api/v1/datasets/current",
            headers={"If-None-Match": '"stale-etag-value"'},
        )
        assert resp.status_code == 200
        assert "etag" in resp.headers

    def test_no_dataset_returns_404(self, client: TestClient):
        """Empty DB returns 404 (no dataset published yet)."""
        resp = client.get("/api/v1/datasets/current")
        assert resp.status_code == 404


# ── Cache Headers ──────────────────────────────────────────────


class TestCacheHeaders:
    """FR-10: Cache-Control headers on entity endpoints."""

    def test_buildings_has_cache_control(
        self, client: TestClient, small_campus: dict
    ):
        resp = client.get("/api/v1/buildings")
        assert resp.status_code == 200
        cc = resp.headers.get("cache-control", "")
        assert "public" in cc
        assert "max-age=" in cc

    def test_rooms_has_cache_control(
        self, client: TestClient, small_campus: dict
    ):
        resp = client.get("/api/v1/rooms")
        assert resp.status_code == 200
        cc = resp.headers.get("cache-control", "")
        assert "public" in cc

    def test_facilities_has_cache_control(
        self, client: TestClient, small_campus: dict
    ):
        resp = client.get("/api/v1/facilities")
        assert resp.status_code == 200
        cc = resp.headers.get("cache-control", "")
        assert "public" in cc

    def test_search_no_cache(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/search", params={"q": "C1"})
        assert resp.status_code == 200
        cc = resp.headers.get("cache-control", "")
        assert "no-store" in cc

    def test_building_detail_has_cache(
        self, client: TestClient, small_campus: dict
    ):
        b = small_campus["buildings"][0]
        resp = client.get(f"/api/v1/buildings/{b.id}")
        assert resp.status_code == 200
        cc = resp.headers.get("cache-control", "")
        assert "public" in cc

    def test_404_no_cache(self, client: TestClient, small_campus: dict):
        """Error responses should not have public cache headers."""
        resp = client.get("/api/v1/buildings/9999")
        assert resp.status_code == 404
        cc = resp.headers.get("cache-control", "")
        assert "public" not in cc


# ── Settings Endpoints ─────────────────────────────────────────


class TestSettingsEndpoints:
    """FR-06: Settings management via admin API."""

    def test_list_settings_seeds_defaults(
        self, admin_client: TestClient, session: Session
    ):
        """First read seeds default settings."""
        resp = admin_client.get("/admin/settings")
        assert resp.status_code == 200
        data = resp.json()
        keys = {s["key"] for s in data}
        assert "kiosk_origin_node_id" in keys
        assert "sync_interval_hours" in keys
        assert "rate_limit_rpm" in keys

    def test_update_settings(self, admin_client: TestClient, session: Session):
        """PUT /admin/settings updates values."""
        # Seed defaults first
        admin_client.get("/admin/settings")

        resp = admin_client.put(
            "/admin/settings",
            json={"settings": {"kiosk_origin_node_id": "42"}},
        )
        assert resp.status_code == 200
        updated = {s["key"]: s["value"] for s in resp.json()}
        assert updated["kiosk_origin_node_id"] == "42"

        # Verify it persisted
        resp2 = admin_client.get("/admin/settings")
        all_settings = {s["key"]: s["value"] for s in resp2.json()}
        assert all_settings["kiosk_origin_node_id"] == "42"

    def test_update_creates_new_key(
        self, admin_client: TestClient, session: Session
    ):
        """PUT with unknown key creates it."""
        resp = admin_client.put(
            "/admin/settings",
            json={"settings": {"custom_key": "custom_value"}},
        )
        assert resp.status_code == 200
        updated = {s["key"]: s["value"] for s in resp.json()}
        assert updated["custom_key"] == "custom_value"

    def test_settings_require_auth(self, client: TestClient):
        """Unauthenticated request is rejected."""
        resp = client.get("/admin/settings")
        assert resp.status_code in (401, 403)

    def test_settings_put_require_auth(self, client: TestClient):
        """Unauthenticated PUT is rejected."""
        resp = client.put(
            "/admin/settings",
            json={"settings": {"key": "val"}},
        )
        assert resp.status_code in (401, 403)
