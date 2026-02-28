"""Tests for map ingest adapter framework and import pipeline."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select

import backend.app.map_ingest.import_pipeline as import_pipeline_module
from backend.app.map_ingest.base_adapter import StagingData
from backend.app.map_ingest.custom_geojson_adapter import CustomGeoJSONAdapter
from backend.app.map_ingest.import_pipeline import ImportPipeline, ImportValidationError
from backend.app.models import Building, Room

FIXTURES = Path(__file__).parent / "fixtures"


class TestStagingData:
    def test_summary(self):
        sd = StagingData()
        sd.buildings = [{"bundle_id": "1", "name": "A"}]
        sd.floors = [{"building_bundle_id": "1", "level": 1}]
        assert sd.summary["buildings"] == 1
        assert sd.summary["floors"] == 1
        assert sd.summary["rooms"] == 0


class TestCustomGeoJSONAdapter:
    BUNDLE = str(FIXTURES / "mapbundle_valid")

    def test_adapter_name(self):
        adapter = CustomGeoJSONAdapter()
        assert adapter.adapter_name() == "custom_geojson"

    def test_load_valid_bundle(self):
        adapter = CustomGeoJSONAdapter()
        data = adapter.load(self.BUNDLE)
        assert len(data.buildings) == 2
        assert len(data.rooms) == 3
        assert len(data.facilities) == 1
        assert len(data.floors) == 3
        assert len(data.entrances) == 2
        assert len(data.pathways) == 1
        assert data.manifest["bundle_version"] == "1"
        assert len(data.attribution["sources"]) == 1

    def test_load_building_coordinates(self):
        adapter = CustomGeoJSONAdapter()
        data = adapter.load(self.BUNDLE)
        b1 = data.buildings[0]
        assert b1["coordinate_lon"] == 105.845
        assert b1["coordinate_lat"] == 21.005

    def test_load_nonexistent_dir(self):
        adapter = CustomGeoJSONAdapter()
        with pytest.raises(FileNotFoundError):
            adapter.load("/nonexistent/path")

    def test_validate_staging_valid(self):
        adapter = CustomGeoJSONAdapter()
        data = adapter.load(self.BUNDLE)
        errors = adapter.validate_staging(data)
        assert len(errors) == 0

    def test_validate_staging_no_buildings(self):
        adapter = CustomGeoJSONAdapter()
        data = StagingData()
        errors = adapter.validate_staging(data)
        assert any("No buildings" in e for e in errors)


class TestImportPipeline:
    BUNDLE = str(FIXTURES / "mapbundle_valid")

    def test_dry_run(self):
        adapter = CustomGeoJSONAdapter()
        pipeline = ImportPipeline(adapter)
        result = pipeline.run(self.BUNDLE, dry_run=True)
        assert result["status"] == "dry_run"
        assert result["staging"]["buildings"] == 2

    def test_full_import(self, session):
        """Full import into test DB session."""
        adapter = CustomGeoJSONAdapter()
        pipeline = ImportPipeline(adapter, session=session)
        result = pipeline.run(self.BUNDLE)
        assert result["status"] == "activated"
        assert result["counts"]["buildings"] == 2
        assert result["counts"]["floors"] == 3
        assert result["counts"]["rooms"] == 3
        assert result["counts"]["facilities"] == 1

        # Verify DB state
        building_count = session.execute(
            select(func.count()).select_from(Building)
        ).scalar_one()
        assert building_count == 2

        room_count = session.execute(
            select(func.count()).select_from(Room)
        ).scalar_one()
        assert room_count == 3

    def test_reimport_is_idempotent(self, session):
        """Running import twice gives same counts."""
        adapter = CustomGeoJSONAdapter()
        pipeline = ImportPipeline(adapter, session=session)
        r1 = pipeline.run(self.BUNDLE)
        r2 = pipeline.run(self.BUNDLE)
        assert r1["counts"] == r2["counts"]

    def test_invalid_bundle_blocked(self):
        """Invalid bundle should raise ImportValidationError."""
        adapter = CustomGeoJSONAdapter()
        pipeline = ImportPipeline(adapter)
        invalid_bundle = str(FIXTURES / "mapbundle_invalid")
        with pytest.raises(ImportValidationError):
            pipeline.run(invalid_bundle, dry_run=True)

    def test_external_session_skips_graph_seed_write(
        self, session, tmp_path, monkeypatch
    ):
        adapter = CustomGeoJSONAdapter()
        seed_path = tmp_path / "graph_seed.json"
        monkeypatch.setattr(import_pipeline_module, "GRAPH_SEED_PATH", str(seed_path))

        pipeline = ImportPipeline(adapter, session=session)
        pipeline.run(self.BUNDLE)

        assert not seed_path.exists()
