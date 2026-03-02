"""Tests for scripts/publish_dataset.py — publish gate and rollback safety."""

from __future__ import annotations

import hashlib
import json

# Adjust path so we can import the script
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.publish_dataset import (
    PublishValidationError,
    _hash_directory,
    validate_candidate,
)

# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------


def _build_valid_dataset(tmp: Path, version: str = "test-v1") -> Path:
    """Create a minimal valid dataset directory."""
    d = tmp / version
    (d / "entities").mkdir(parents=True)
    (d / "graph").mkdir(parents=True)

    for name in ("buildings", "floors", "rooms", "facilities"):
        (d / "entities" / f"{name}.json").write_text(json.dumps([{"id": 1}]))

    (d / "graph" / "nodes.json").write_text(json.dumps([{"id": 1}]))
    (d / "graph" / "edges.json").write_text(json.dumps([{"id": 1}]))
    (d / "package.zip").write_bytes(b"fake-zip-content")

    # Compute checksum BEFORE writing manifest (matches build_dataset.py)
    checksum = _hash_directory(d)
    manifest = {
        "version": version,
        "checksum": checksum,
        "created_at": "2025-01-01T00:00:00Z",
        "counts": {
            "buildings": 1,
            "floors": 1,
            "rooms": 1,
            "facilities": 1,
            "nodes": 1,
            "edges": 1,
        },
        "kiosk_package": {
            "file": "package.zip",
            "checksum": hashlib.sha256((d / "package.zip").read_bytes()).hexdigest(),
            "size": (d / "package.zip").stat().st_size,
        },
    }
    (d / "manifest.json").write_text(json.dumps(manifest))

    return d


@pytest.fixture()
def workspace(tmp_path, monkeypatch):
    """Set up a temporary datasets workspace and patch module-level paths."""
    datasets = tmp_path / "data" / "datasets"
    datasets.mkdir(parents=True)

    import scripts.publish_dataset as mod

    monkeypatch.setattr(mod, "DATASETS_BASE", datasets)
    monkeypatch.setattr(mod, "CURRENT_LINK", datasets / "current")
    monkeypatch.setattr(mod, "LKG_LINK", datasets / "last-known-good")

    return datasets


# ------------------------------------------------------------------
# Validation tests
# ------------------------------------------------------------------


class TestValidation:
    def test_valid_dataset_passes(self, workspace):
        d = _build_valid_dataset(workspace, "v1")
        manifest = validate_candidate(d)
        assert manifest["version"] == "v1"

    def test_missing_directory_fails(self, workspace):
        with pytest.raises(PublishValidationError, match="Not a directory"):
            validate_candidate(workspace / "nonexistent")

    def test_missing_required_file_fails(self, workspace):
        d = _build_valid_dataset(workspace, "v-incomplete")
        (d / "graph" / "edges.json").unlink()
        with pytest.raises(PublishValidationError, match="Missing required file"):
            validate_candidate(d)

    def test_checksum_mismatch_fails(self, workspace):
        d = _build_valid_dataset(workspace, "v-tampered")
        # Tamper with a file after build
        (d / "entities" / "buildings.json").write_text(json.dumps([{"id": 999}]))
        with pytest.raises(PublishValidationError, match="Checksum mismatch"):
            validate_candidate(d)

    def test_empty_buildings_fails(self, workspace):
        d = _build_valid_dataset(workspace, "v-empty")
        # Write manifest with zero buildings — checksum unchanged since
        # _hash_directory excludes manifest.json
        manifest_path = d / "manifest.json"
        m = json.loads(manifest_path.read_text())
        m["counts"]["buildings"] = 0
        manifest_path.write_text(json.dumps(m))
        with pytest.raises(PublishValidationError, match="Zero buildings"):
            validate_candidate(d)

    def test_zero_nodes_fails(self, workspace):
        d = _build_valid_dataset(workspace, "v-no-graph")
        m_path = d / "manifest.json"
        m = json.loads(m_path.read_text())
        m["counts"]["nodes"] = 0
        m_path.write_text(json.dumps(m))
        with pytest.raises(PublishValidationError, match="Zero nodes"):
            validate_candidate(d)


# ------------------------------------------------------------------
# Publish tests
# ------------------------------------------------------------------


class TestPublish:
    def test_first_publish_creates_current(self, workspace):
        d = _build_valid_dataset(workspace, "v1")
        import scripts.publish_dataset as mod

        mod.publish(d)

        current = workspace / "current"
        assert current.is_symlink()
        assert current.resolve() == d.resolve()

    def test_second_publish_moves_lkg(self, workspace):
        v1 = _build_valid_dataset(workspace, "v1")
        v2 = _build_valid_dataset(workspace, "v2")
        import scripts.publish_dataset as mod

        mod.publish(v1)
        mod.publish(v2)

        current = workspace / "current"
        lkg = workspace / "last-known-good"

        assert current.resolve() == v2.resolve()
        assert lkg.is_symlink()
        assert lkg.resolve() == v1.resolve()

    def test_publish_idempotent(self, workspace):
        """Publishing the same version twice should not break anything."""
        v1 = _build_valid_dataset(workspace, "v1")
        import scripts.publish_dataset as mod

        mod.publish(v1)
        mod.publish(v1)

        current = workspace / "current"
        assert current.resolve() == v1.resolve()

    def test_bad_dataset_blocks_publish(self, workspace):
        """A tampered dataset must not replace the current pointer."""
        v1 = _build_valid_dataset(workspace, "v1")
        import scripts.publish_dataset as mod

        mod.publish(v1)

        bad = _build_valid_dataset(workspace, "v-bad")
        (bad / "entities" / "buildings.json").write_text("CORRUPTED")

        with pytest.raises(PublishValidationError):
            mod.publish(bad)

        # Current must still point to v1
        current = workspace / "current"
        assert current.resolve() == v1.resolve()


# ------------------------------------------------------------------
# Rollback tests
# ------------------------------------------------------------------


class TestRollback:
    def test_rollback_restores_lkg(self, workspace):
        v1 = _build_valid_dataset(workspace, "v1")
        v2 = _build_valid_dataset(workspace, "v2")
        import scripts.publish_dataset as mod

        mod.publish(v1)
        mod.publish(v2)

        # Now rollback
        mod.rollback()

        current = workspace / "current"
        assert current.resolve() == v1.resolve()

    def test_rollback_no_lkg_exits(self, workspace):
        """Rollback with no last-known-good should exit with error."""
        import scripts.publish_dataset as mod

        with pytest.raises(SystemExit):
            mod.rollback()
