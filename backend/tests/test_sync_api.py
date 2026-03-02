"""Tests for private kiosk sync endpoints (/sync/*)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app


def _build_version_dir(base: Path, version: str) -> Path:
    d = base / version
    d.mkdir(parents=True)
    manifest = {
        "version": version,
        "checksum": "abc123",
        "created_at": "2026-03-01T00:00:00+00:00",
        "notes": "test",
        "kiosk_package": {
            "file": "package.zip",
            "checksum": "pkg-checksum",
            "size": 4,
        },
    }
    (d / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (d / "package.zip").write_bytes(b"zip!")
    return d


@pytest.fixture()
def sync_workspace(tmp_path: Path, monkeypatch):
    datasets = tmp_path / "data" / "datasets"
    datasets.mkdir(parents=True)

    import backend.app.routers.sync as sync_mod

    monkeypatch.setattr(sync_mod, "DATASETS_BASE", datasets)
    monkeypatch.setattr(sync_mod, "CURRENT_LINK", datasets / "current")
    return datasets


class TestSyncPrivate:
    def test_latest_404_without_current(self, sync_workspace: Path):
        client = TestClient(create_app(app_mode="private"))
        resp = client.get("/sync/latest")
        assert resp.status_code == 404

    def test_latest_returns_manifest(self, sync_workspace: Path):
        v1 = _build_version_dir(sync_workspace, "v1")
        (sync_workspace / "current").symlink_to(v1.name)

        client = TestClient(create_app(app_mode="private"))
        resp = client.get("/sync/latest")
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["version"] == "v1"
        assert payload["package_url"] == "/sync/package/v1"
        assert "etag" in resp.headers

    def test_latest_if_none_match_returns_304(self, sync_workspace: Path):
        v1 = _build_version_dir(sync_workspace, "v1")
        (sync_workspace / "current").symlink_to(v1.name)
        client = TestClient(create_app(app_mode="private"))

        first = client.get("/sync/latest")
        etag = first.headers["etag"]
        second = client.get("/sync/latest", headers={"If-None-Match": etag})
        assert second.status_code == 304

    def test_package_download(self, sync_workspace: Path):
        _build_version_dir(sync_workspace, "v2")
        client = TestClient(create_app(app_mode="private"))
        resp = client.get("/sync/package/v2")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/zip")
        assert resp.content == b"zip!"


class TestSyncPublic:
    def test_public_mode_does_not_expose_sync_routes(self):
        client = TestClient(create_app(app_mode="public"))
        resp = client.get("/sync/latest")
        assert resp.status_code == 404
