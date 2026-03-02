"""Tests for GeoJSON API endpoints.

Validates:
- GET /api/v1/buildings/geojson returns GeoJSON FeatureCollection
- GET /api/v1/facilities/geojson returns GeoJSON FeatureCollection
- Features only include entities with valid coordinates
- Correct response shape and properties
- Cache-Control headers set on GeoJSON responses
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.dependencies import get_db
from backend.app.main import create_app
from backend.app.models import Building, Facility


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


class TestBuildingsGeoJSON:
    """GET /api/v1/buildings/geojson"""

    def test_returns_feature_collection(self, client: TestClient, small_campus):
        resp = client.get("/api/v1/buildings/geojson")
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "FeatureCollection"
        assert isinstance(data["features"], list)

    def test_features_have_point_geometry(self, client: TestClient, small_campus):
        resp = client.get("/api/v1/buildings/geojson")
        data = resp.json()
        for feat in data["features"]:
            assert feat["type"] == "Feature"
            assert feat["geometry"]["type"] == "Point"
            coords = feat["geometry"]["coordinates"]
            assert len(coords) == 2
            # coordinates are [lon, lat]
            assert isinstance(coords[0], float)
            assert isinstance(coords[1], float)

    def test_features_have_expected_properties(
        self, client: TestClient, small_campus
    ):
        resp = client.get("/api/v1/buildings/geojson")
        data = resp.json()
        assert len(data["features"]) == 2  # 2 buildings in small_campus
        props = data["features"][0]["properties"]
        assert "id" in props
        assert "name" in props
        assert "code" in props
        assert "name_vi" in props
        assert "name_en" in props
        assert "type" in props
        assert "entrance_node_id" in props

    def test_includes_entrance_node_id(self, client: TestClient, small_campus):
        resp = client.get("/api/v1/buildings/geojson")
        data = resp.json()
        node_ids = [f["properties"]["entrance_node_id"] for f in data["features"]]
        assert all(nid is not None for nid in node_ids)

    def test_excludes_buildings_without_coords(self, client: TestClient, session):
        """Buildings without coordinate_lat/lon should be excluded."""
        b_no_coords = Building(
            name="No Coords",
            code="NC",
            type="academic",
            # No coordinate_lat/lon set
        )
        b_with_coords = Building(
            name="With Coords",
            code="WC",
            type="academic",
            coordinate_lat=21.005,
            coordinate_lon=105.845,
        )
        session.add_all([b_no_coords, b_with_coords])
        session.flush()

        resp = client.get("/api/v1/buildings/geojson")
        data = resp.json()
        assert len(data["features"]) == 1
        assert data["features"][0]["properties"]["code"] == "WC"

    def test_has_cache_control_header(self, client: TestClient, small_campus):
        resp = client.get("/api/v1/buildings/geojson")
        assert "public" in resp.headers.get("cache-control", "")

    def test_empty_buildings_returns_empty_collection(
        self, client: TestClient, session
    ):
        resp = client.get("/api/v1/buildings/geojson")
        data = resp.json()
        assert data["type"] == "FeatureCollection"
        assert data["features"] == []


class TestFacilitiesGeoJSON:
    """GET /api/v1/facilities/geojson"""

    def test_returns_feature_collection(self, client: TestClient, small_campus):
        resp = client.get("/api/v1/facilities/geojson")
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "FeatureCollection"
        assert isinstance(data["features"], list)

    def test_features_have_expected_properties(
        self, client: TestClient, small_campus
    ):
        resp = client.get("/api/v1/facilities/geojson")
        data = resp.json()
        assert len(data["features"]) == 1  # 1 parking in small_campus
        props = data["features"][0]["properties"]
        assert "id" in props
        assert "type" in props
        assert "label_vi" in props
        assert "label_en" in props
        assert "node_id" in props

    def test_coordinates_are_lon_lat(self, client: TestClient, small_campus):
        resp = client.get("/api/v1/facilities/geojson")
        data = resp.json()
        feat = data["features"][0]
        coords = feat["geometry"]["coordinates"]
        # Parking is at lat=21.0055, lon=105.8455
        assert abs(coords[0] - 105.8455) < 0.001  # lon
        assert abs(coords[1] - 21.0055) < 0.001  # lat

    def test_excludes_facilities_without_coords(self, client: TestClient, session):
        """Facilities without coordinates should be excluded."""
        f_no_coords = Facility(
            type="atm",
            label_en="ATM No Coords",
        )
        f_with_coords = Facility(
            type="parking",
            label_en="Parking",
            coordinate_lat=21.005,
            coordinate_lon=105.845,
        )
        session.add_all([f_no_coords, f_with_coords])
        session.flush()

        resp = client.get("/api/v1/facilities/geojson")
        data = resp.json()
        assert len(data["features"]) == 1
        assert data["features"][0]["properties"]["label_en"] == "Parking"

    def test_has_cache_control_header(self, client: TestClient, small_campus):
        resp = client.get("/api/v1/facilities/geojson")
        assert "public" in resp.headers.get("cache-control", "")
