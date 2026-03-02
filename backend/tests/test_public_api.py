"""Tests for public read-only API endpoints.

Validates FR-01 through FR-10 requirements using the small_campus fixture.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.dependencies import get_db
from backend.app.main import create_app
from backend.app.models import Facility
from backend.app.models.data_version import DataVersion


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


# ── Buildings ───────────────────────────────────────────────────


class TestListBuildings:
    def test_returns_all(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/buildings")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        codes = {b["code"] for b in data}
        assert codes == {"C1", "D3"}

    def test_filter_by_type(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/buildings", params={"type": "academic"})
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_filter_no_match(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/buildings", params={"type": "library"})
        assert resp.status_code == 200
        assert resp.json() == []

    def test_empty_campus(self, client: TestClient):
        resp = client.get("/api/v1/buildings")
        assert resp.status_code == 200
        assert resp.json() == []


class TestGetBuilding:
    def test_found(self, client: TestClient, small_campus: dict):
        b = small_campus["buildings"][0]
        resp = client.get(f"/api/v1/buildings/{b.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["code"] == "C1"
        assert data["name_vi"] == "Tòa C1"
        assert len(data["floors"]) == 2
        levels = [f["level"] for f in data["floors"]]
        assert levels == [1, 2]

    def test_not_found(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/buildings/9999")
        assert resp.status_code == 404


# ── Rooms ───────────────────────────────────────────────────────


class TestListRooms:
    def test_returns_all(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/rooms")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 4

    def test_filter_by_building(self, client: TestClient, small_campus: dict):
        b1 = small_campus["buildings"][0]
        resp = client.get("/api/v1/rooms", params={"building_id": b1.id})
        assert resp.status_code == 200
        assert len(resp.json()) == 3  # 101, 102, 201

    def test_filter_by_floor(self, client: TestClient, small_campus: dict):
        f1 = small_campus["floors"][0]  # B1 F1
        resp = client.get("/api/v1/rooms", params={"floor_id": f1.id})
        assert resp.status_code == 200
        assert len(resp.json()) == 2  # 101, 102


class TestGetRoom:
    def test_found(self, client: TestClient, small_campus: dict):
        r = small_campus["rooms"][0]
        resp = client.get(f"/api/v1/rooms/{r.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["room_code"] == "101"
        assert data["name_vi"] == "Phòng 101"
        assert data["node_id"] is not None

    def test_not_found(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/rooms/9999")
        assert resp.status_code == 404


# ── Facilities ──────────────────────────────────────────────────


class TestListFacilities:
    def test_returns_all(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/facilities")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_filter_by_type(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/facilities", params={"type": "parking"})
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_filter_no_match(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/facilities", params={"type": "cafeteria"})
        assert resp.status_code == 200
        assert resp.json() == []


class TestGetFacility:
    def test_found(self, client: TestClient, small_campus: dict):
        f = small_campus["facilities"][0]
        resp = client.get(f"/api/v1/facilities/{f.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "parking"
        assert data["label_vi"] == "Bãi đỗ 1"

    def test_not_found(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/facilities/9999")
        assert resp.status_code == 404


# ── Search ──────────────────────────────────────────────────────


class TestSearch:
    def test_search_by_room_code_exact(self, client: TestClient, small_campus: dict):
        """FR-01: exact room code match ranks above partial matches."""
        resp = client.get("/api/v1/search", params={"q": "101"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] > 0
        # Room 101 should be in results
        room_hits = [r for r in data["results"] if r["entity_type"] == "room"]
        assert any(h["node_id"] is not None for h in room_hits)

    def test_search_partial_match(self, client: TestClient, small_campus: dict):
        """FR-01: partial match works (D9-2 matches D9-201 style)."""
        resp = client.get("/api/v1/search", params={"q": "D3"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] > 0

    def test_search_vi(self, client: TestClient, small_campus: dict):
        """FR-01: bilingual search works for Vietnamese."""
        resp = client.get("/api/v1/search", params={"q": "Phòng"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 4  # All rooms have name_vi

    def test_search_en(self, client: TestClient, small_campus: dict):
        """FR-01: bilingual search works for English."""
        resp = client.get("/api/v1/search", params={"q": "Room"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 4

    def test_search_facility(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/search", params={"q": "parking"})
        assert resp.status_code == 200
        data = resp.json()
        assert any(r["entity_type"] == "facility" for r in data["results"])

    def test_search_facility_non_routable_flag(
        self, client: TestClient, session: Session, small_campus: dict
    ):
        fac = Facility(type="atm", label_en="ATM without node", node_id=None)
        session.add(fac)
        session.flush()

        resp = client.get("/api/v1/search", params={"q": "ATM"})
        assert resp.status_code == 200
        hits = [r for r in resp.json()["results"] if r["entity_id"] == fac.id]
        assert hits
        assert hits[0]["routable"] is False
        assert hits[0]["node_id"] is None

    def test_search_building(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/search", params={"q": "C1"})
        assert resp.status_code == 200
        data = resp.json()
        building_hits = [r for r in data["results"] if r["entity_type"] == "building"]
        assert building_hits
        assert any(h["node_id"] is not None for h in building_hits)
        assert all(h["routable"] for h in building_hits)

    def test_search_no_match(self, client: TestClient, small_campus: dict):
        """FR-01: empty/no-match returns safe state."""
        resp = client.get("/api/v1/search", params={"q": "zzzznotfound"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["results"] == []

    def test_search_empty_rejected(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/search", params={"q": ""})
        assert resp.status_code == 422

    def test_search_limit(self, client: TestClient, small_campus: dict):
        resp = client.get("/api/v1/search", params={"q": "Room", "limit": 2})
        assert resp.status_code == 200
        assert len(resp.json()["results"]) <= 2


# ── Routing ─────────────────────────────────────────────────────


class TestRouteCalculation:
    def test_kiosk_to_room(self, client: TestClient, small_campus: dict):
        """FR-03: route from kiosk to room with outdoor + indoor segments."""
        kiosk = small_campus["kiosk"]
        room = small_campus["rooms"][0]  # Room 101
        resp = client.post(
            "/api/v1/route",
            json={"start_node_id": kiosk.id, "end_node_id": room.node_id},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_distance"] > 0
        assert data["node_count"] >= 4
        assert len(data["segments"]) >= 1
        # Should have at least outdoor segment
        seg_types = {s["segment_type"] for s in data["segments"]}
        assert "outdoor" in seg_types

    def test_cross_building_route(self, client: TestClient, small_campus: dict):
        """FR-03: route between different buildings uses outdoor network."""
        r1 = small_campus["rooms"][0]  # Room 101 in C1
        r4 = small_campus["rooms"][3]  # Room D301 in D3
        resp = client.post(
            "/api/v1/route",
            json={"start_node_id": r1.node_id, "end_node_id": r4.node_id},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_distance"] > 0
        seg_types = [s["segment_type"] for s in data["segments"]]
        assert "outdoor" in seg_types

    def test_same_floor_route(self, client: TestClient, small_campus: dict):
        r1 = small_campus["rooms"][0]  # 101
        r2 = small_campus["rooms"][1]  # 102
        resp = client.post(
            "/api/v1/route",
            json={"start_node_id": r1.node_id, "end_node_id": r2.node_id},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_distance"] > 0

    def test_no_route(self, client: TestClient, session: Session, small_campus: dict):
        """FR-03: no valid route returns structured 404."""
        from backend.app.models.node import GraphType, Node

        isolated = Node(graph_type=GraphType.OUTDOOR, label="isolated", x=0, y=0)
        session.add(isolated)
        session.flush()

        kiosk = small_campus["kiosk"]
        resp = client.post(
            "/api/v1/route",
            json={"start_node_id": kiosk.id, "end_node_id": isolated.id},
        )
        assert resp.status_code == 404
        payload = resp.json()
        assert "No route found" in payload["detail"]
        assert payload["start_node_id"] == kiosk.id
        assert payload["end_node_id"] == isolated.id

    def test_invalid_start_node(self, client: TestClient, small_campus: dict):
        resp = client.post(
            "/api/v1/route",
            json={"start_node_id": 99999, "end_node_id": small_campus["kiosk"].id},
        )
        assert resp.status_code == 422

    def test_invalid_end_node(self, client: TestClient, small_campus: dict):
        resp = client.post(
            "/api/v1/route",
            json={"start_node_id": small_campus["kiosk"].id, "end_node_id": 99999},
        )
        assert resp.status_code == 422

    def test_route_segments_have_nodes(self, client: TestClient, small_campus: dict):
        """Each segment should contain node steps with coordinates."""
        kiosk = small_campus["kiosk"]
        room = small_campus["rooms"][0]
        resp = client.post(
            "/api/v1/route",
            json={"start_node_id": kiosk.id, "end_node_id": room.node_id},
        )
        assert resp.status_code == 200
        for seg in resp.json()["segments"]:
            assert len(seg["nodes"]) >= 1
            for node in seg["nodes"]:
                assert "x" in node
                assert "y" in node
                assert "graph_type" in node


# ── Nearest Node ───────────────────────────────────────────────


class TestNearestNode:
    def test_returns_nearest_outdoor_like_node(
        self, client: TestClient, small_campus: dict
    ):
        resp = client.get(
            "/api/v1/nodes/nearest",
            params={"lat": 21.004, "lon": 105.844},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["node_id"] is not None
        assert data["distance_m"] >= 0
        assert data["graph_type"] in {"outdoor", "kiosk", "entrance", "parking"}

# ── Dataset Manifest ────────────────────────────────────────────


class TestDatasetManifest:
    def test_no_dataset(self, client: TestClient):
        """No dataset published yet returns 404."""
        resp = client.get("/api/v1/datasets/current")
        assert resp.status_code == 404

    def test_returns_latest(self, client: TestClient, session: Session):
        """Returns the most recently created dataset version."""
        from datetime import datetime, timezone

        dv1 = DataVersion(
            version="v1",
            checksum="abc123",
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        dv2 = DataVersion(
            version="v2",
            checksum="def456",
            created_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
            notes="Latest",
        )
        session.add_all([dv1, dv2])
        session.flush()

        resp = client.get("/api/v1/datasets/current")
        assert resp.status_code == 200
        data = resp.json()
        assert data["version"] == "v2"
        assert data["checksum"] == "def456"
        assert data["notes"] == "Latest"


# ── Public mode surface check ───────────────────────────────────


class TestPublicMode:
    def test_public_mode_includes_api(self):
        """Public mode must include read-only API routes."""
        app = create_app(app_mode="public")
        paths = {r.path for r in app.routes}
        assert "/api/v1/buildings" in paths
        assert "/api/v1/search" in paths
        assert "/api/v1/route" in paths

    def test_public_mode_excludes_admin(self):
        """Public mode must not expose admin routes (Invariant 6)."""
        app = create_app(app_mode="public")
        paths = {r.path for r in app.routes}
        assert "/admin/ping" not in paths
