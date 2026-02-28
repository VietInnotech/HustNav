"""Tests for admin operation endpoints (FR-06).

Verifies import, graph, dataset build/publish/rollback, and status
endpoints work correctly behind auth.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest import mock
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app


# ── Helpers ─────────────────────────────────────────────────────


def _admin_client() -> tuple[TestClient, dict[str, str]]:
    """Create a private-mode test client with valid admin auth headers."""
    import backend.app.auth as auth_mod
    from backend.app.auth import create_admin_token

    original = auth_mod.ADMIN_JWT_SECRET
    auth_mod.ADMIN_JWT_SECRET = "test-secret-for-admin-endpoints-32b"
    try:
        token = create_admin_token("test-admin")
        client = TestClient(create_app(app_mode="private"))
        headers = {"Authorization": f"Bearer {token}"}
    finally:
        auth_mod.ADMIN_JWT_SECRET = original

    # Patch secret for request validation too
    auth_mod.ADMIN_JWT_SECRET = "test-secret-for-admin-endpoints-32b"
    return client, headers


@pytest.fixture()
def admin():
    """Provide admin client and headers, restore secret after test."""
    import backend.app.auth as auth_mod

    original = auth_mod.ADMIN_JWT_SECRET
    client, headers = _admin_client()
    yield client, headers
    auth_mod.ADMIN_JWT_SECRET = original


# ── Auth Guard Tests ────────────────────────────────────────────


class TestAdminEndpointsRequireAuth:
    """All admin endpoints reject unauthenticated requests."""

    def test_import_requires_auth(self) -> None:
        client = TestClient(create_app(app_mode="private"))
        resp = client.post("/admin/import", json={"source_path": "/tmp/x"})
        assert resp.status_code in (401, 403)

    def test_graph_generate_requires_auth(self) -> None:
        client = TestClient(create_app(app_mode="private"))
        resp = client.post("/admin/graph/generate")
        assert resp.status_code in (401, 403)

    def test_graph_validate_requires_auth(self) -> None:
        client = TestClient(create_app(app_mode="private"))
        resp = client.post("/admin/graph/validate")
        assert resp.status_code in (401, 403)

    def test_dataset_build_requires_auth(self) -> None:
        client = TestClient(create_app(app_mode="private"))
        resp = client.post("/admin/dataset/build")
        assert resp.status_code in (401, 403)

    def test_dataset_publish_requires_auth(self) -> None:
        client = TestClient(create_app(app_mode="private"))
        resp = client.post("/admin/dataset/publish", json={"version": "v1"})
        assert resp.status_code in (401, 403)

    def test_dataset_rollback_requires_auth(self) -> None:
        client = TestClient(create_app(app_mode="private"))
        resp = client.post("/admin/dataset/rollback")
        assert resp.status_code in (401, 403)

    def test_dataset_status_requires_auth(self) -> None:
        client = TestClient(create_app(app_mode="private"))
        resp = client.get("/admin/dataset/status")
        assert resp.status_code in (401, 403)

    def test_dataset_versions_requires_auth(self) -> None:
        client = TestClient(create_app(app_mode="private"))
        resp = client.get("/admin/dataset/versions")
        assert resp.status_code in (401, 403)


# ── Import Endpoint ─────────────────────────────────────────────


class TestImportEndpoint:
    """POST /admin/import."""

    def test_import_bad_adapter(self, admin) -> None:
        client, headers = admin
        resp = client.post(
            "/admin/import",
            json={"source_path": "/tmp/x", "adapter": "bogus"},
            headers=headers,
        )
        assert resp.status_code == 400
        assert "bogus" in resp.json()["detail"]

    def test_import_source_not_found(self, admin) -> None:
        client, headers = admin
        with patch(
            "backend.app.map_ingest.import_pipeline.ImportPipeline",
        ) as mock_cls:
            mock_cls.return_value.run.side_effect = FileNotFoundError("/nonexistent")
            resp = client.post(
                "/admin/import",
                json={"source_path": "/nonexistent", "adapter": "custom"},
                headers=headers,
            )
        assert resp.status_code == 404

    def test_import_success_mocked(self, admin) -> None:
        client, headers = admin
        with patch(
            "backend.app.map_ingest.import_pipeline.ImportPipeline",
        ) as mock_cls:
            mock_cls.return_value.run.return_value = {
                "status": "activated",
                "counts": {"buildings": 5, "rooms": 20},
            }
            resp = client.post(
                "/admin/import",
                json={"source_path": "/tmp/bundle", "adapter": "custom"},
                headers=headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "activated"
        assert data["counts"]["buildings"] == 5

    def test_import_dry_run(self, admin) -> None:
        client, headers = admin
        with patch(
            "backend.app.map_ingest.import_pipeline.ImportPipeline",
        ) as mock_cls:
            mock_cls.return_value.run.return_value = {
                "status": "dry_run",
                "counts": {"buildings": 3},
            }
            resp = client.post(
                "/admin/import",
                json={
                    "source_path": "/tmp/bundle",
                    "adapter": "custom",
                    "dry_run": True,
                },
                headers=headers,
            )
        assert resp.status_code == 200
        assert resp.json()["status"] == "dry_run"


# ── Graph Endpoints ─────────────────────────────────────────────


class TestGraphEndpoints:
    """POST /admin/graph/generate and /admin/graph/validate."""

    def test_graph_generate_success(self, admin) -> None:
        client, headers = admin
        with patch("scripts.generate_nav_graph.run_graph_generation") as mock_gen:
            mock_gen.return_value = {
                "total_nodes": 100,
                "total_edges": 150,
                "outdoor_nodes": 80,
                "indoor_nodes": 20,
            }
            resp = client.post("/admin/graph/generate", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "completed"
        assert data["total_nodes"] == 100
        assert data["total_edges"] == 150

    def test_graph_generate_custom_params(self, admin) -> None:
        client, headers = admin
        with patch("scripts.generate_nav_graph.run_graph_generation") as mock_gen:
            mock_gen.return_value = {"total_nodes": 50, "total_edges": 60}
            resp = client.post(
                "/admin/graph/generate",
                json={"zoom": 17, "snap_radius": 3.0},
                headers=headers,
            )
        assert resp.status_code == 200
        mock_gen.assert_called_once()
        call_kwargs = mock_gen.call_args[1]
        assert call_kwargs["zoom"] == 17
        assert call_kwargs["snap_radius"] == 3.0

    def test_graph_validate_pass(self, admin) -> None:
        client, headers = admin
        with patch("scripts.validate_graph.run_validation") as mock_val:
            mock_val.return_value = {
                "errors": 0,
                "warnings": 2,
                "nodes": 100,
                "edges": 150,
            }
            resp = client.post("/admin/graph/validate", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "pass"
        assert data["warnings"] == 2

    def test_graph_validate_fail(self, admin) -> None:
        client, headers = admin
        with patch("scripts.validate_graph.run_validation") as mock_val:
            mock_val.return_value = {"errors": 3, "warnings": 5, "nodes": 50, "edges": 40}
            resp = client.post("/admin/graph/validate", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "fail"
        assert data["errors"] == 3


# ── Dataset Build ───────────────────────────────────────────────


class TestDatasetBuild:
    """POST /admin/dataset/build."""

    def test_build_success(self, admin, tmp_path) -> None:
        client, headers = admin
        out_dir = tmp_path / "20260228T120000Z"
        out_dir.mkdir()
        manifest = {"version": "20260228T120000Z", "counts": {"buildings": 69, "rooms": 934}}
        (out_dir / "manifest.json").write_text(json.dumps(manifest))

        with patch("scripts.build_dataset.build_dataset") as mock_build:
            mock_build.return_value = str(out_dir)
            resp = client.post(
                "/admin/dataset/build",
                json={"version": "20260228T120000Z"},
                headers=headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "built"
        assert data["version"] == "20260228T120000Z"
        assert data["counts"]["buildings"] == 69

    def test_build_auto_version(self, admin, tmp_path) -> None:
        client, headers = admin
        out_dir = tmp_path / "auto"
        out_dir.mkdir()
        (out_dir / "manifest.json").write_text(json.dumps({"counts": {}}))

        with patch("scripts.build_dataset.build_dataset") as mock_build:
            mock_build.return_value = str(out_dir)
            resp = client.post("/admin/dataset/build", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "built"


# ── Dataset Publish ─────────────────────────────────────────────


class TestDatasetPublish:
    """POST /admin/dataset/publish."""

    def test_publish_version_not_found(self, admin) -> None:
        client, headers = admin
        resp = client.post(
            "/admin/dataset/publish",
            json={"version": "nonexistent-version-xyz"},
            headers=headers,
        )
        assert resp.status_code == 404

    def test_publish_success(self, admin, tmp_path) -> None:
        client, headers = admin
        with patch("backend.app.routers.admin.DATASETS_BASE", tmp_path):
            version_dir = tmp_path / "v1"
            version_dir.mkdir()
            with patch("scripts.publish_dataset.publish") as mock_pub:
                resp = client.post(
                    "/admin/dataset/publish",
                    json={"version": "v1"},
                    headers=headers,
                )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "published"
        assert data["version"] == "v1"

    def test_publish_validation_error(self, admin, tmp_path) -> None:
        client, headers = admin
        from scripts.publish_dataset import PublishValidationError

        with patch("backend.app.routers.admin.DATASETS_BASE", tmp_path):
            version_dir = tmp_path / "v2"
            version_dir.mkdir()
            with patch(
                "scripts.publish_dataset.publish",
                side_effect=PublishValidationError("checksum mismatch"),
            ):
                resp = client.post(
                    "/admin/dataset/publish",
                    json={"version": "v2"},
                    headers=headers,
                )
        assert resp.status_code == 422


# ── Dataset Rollback ────────────────────────────────────────────


class TestDatasetRollback:
    """POST /admin/dataset/rollback."""

    def test_rollback_no_lkg(self, admin) -> None:
        client, headers = admin
        with patch("scripts.publish_dataset.rollback", side_effect=SystemExit(1)):
            resp = client.post("/admin/dataset/rollback", headers=headers)
        assert resp.status_code == 409

    def test_rollback_success(self, admin, tmp_path) -> None:
        client, headers = admin
        # Set up symlink for current version check
        with (
            patch("scripts.publish_dataset.rollback"),
            patch("backend.app.routers.admin.DATASETS_BASE", tmp_path),
        ):
            # Create a fake current symlink
            current = tmp_path / "current"
            target = tmp_path / "v-prev"
            target.mkdir()
            current.symlink_to(target)

            resp = client.post("/admin/dataset/rollback", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "rolled_back"


# ── Dataset Status ──────────────────────────────────────────────


class TestDatasetStatus:
    """GET /admin/dataset/status and /admin/dataset/versions."""

    def test_status_no_datasets(self, admin, tmp_path) -> None:
        client, headers = admin
        # Mock DB to return empty result set
        mock_session = MagicMock()
        mock_session.execute.return_value.scalars.return_value.all.return_value = []

        def _mock_get_db():
            yield mock_session

        from backend.app.dependencies import get_db

        app = client.app
        app.dependency_overrides[get_db] = _mock_get_db
        try:
            with patch("backend.app.routers.admin.DATASETS_BASE", tmp_path):
                resp = client.get("/admin/dataset/status", headers=headers)
            assert resp.status_code == 200
            data = resp.json()
            assert data["current_version"] is None
            assert data["versions"] == []
        finally:
            app.dependency_overrides.pop(get_db, None)

    def test_versions_endpoint_returns_list(self, admin) -> None:
        client, headers = admin
        mock_session = MagicMock()
        mock_session.execute.return_value.scalars.return_value.all.return_value = []

        def _mock_get_db():
            yield mock_session

        from backend.app.dependencies import get_db

        app = client.app
        app.dependency_overrides[get_db] = _mock_get_db
        try:
            resp = client.get("/admin/dataset/versions", headers=headers)
            assert resp.status_code == 200
            assert resp.json() == []
        finally:
            app.dependency_overrides.pop(get_db, None)
