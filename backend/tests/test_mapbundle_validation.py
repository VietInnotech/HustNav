"""Tests for MapBundle v1 validation."""

from __future__ import annotations

from pathlib import Path

from scripts.validate_mapbundle import validate_bundle

FIXTURES = Path(__file__).parent / "fixtures"


class TestValidBundle:
    """Tests against backend/tests/fixtures/mapbundle_valid/."""

    BUNDLE = str(FIXTURES / "mapbundle_valid")

    def test_valid_bundle_passes(self):
        result = validate_bundle(self.BUNDLE)
        assert len(result["errors"]) == 0

    def test_valid_bundle_has_info(self):
        result = validate_bundle(self.BUNDLE)
        assert len(result["info"]) > 0

    def test_strict_mode_passes(self):
        result = validate_bundle(self.BUNDLE, strict=True)
        assert len(result["errors"]) == 0


class TestInvalidBundle:
    """Tests against backend/tests/fixtures/mapbundle_invalid/."""

    BUNDLE = str(FIXTURES / "mapbundle_invalid")

    def test_invalid_manifest_schema(self):
        """Missing bundle_version should fail schema."""
        result = validate_bundle(self.BUNDLE)
        schema_errors = [e for e in result["errors"] if "manifest.json" in e]
        assert len(schema_errors) > 0

    def test_orphan_room_building_ref(self):
        """Room referencing non-existent building_id should fail."""
        result = validate_bundle(self.BUNDLE)
        ref_errors = [e for e in result["errors"] if "non-existent building_id" in e]
        assert len(ref_errors) > 0

    def test_missing_attribution(self):
        """No attribution.json should fail."""
        result = validate_bundle(self.BUNDLE)
        attr_errors = [e for e in result["errors"] if "attribution" in e.lower()]
        assert len(attr_errors) > 0


class TestMissingDir:
    """Test with non-existent directory."""

    def test_nonexistent_dir(self):
        result = validate_bundle("/nonexistent/path")
        assert len(result["errors"]) > 0
        assert "not found" in result["errors"][0].lower()
