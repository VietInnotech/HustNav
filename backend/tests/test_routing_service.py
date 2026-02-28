"""Tests for the routing service module.

Validates Dijkstra and route segmentation logic directly
against the small_campus fixture.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.models.node import GraphType, Node
from backend.app.services.routing import compute_route, dijkstra


class TestDijkstraService:
    def test_kiosk_to_room(self, session: Session, small_campus: dict):
        kiosk = small_campus["kiosk"]
        rn1 = small_campus["room_nodes"][0]
        result = dijkstra(session, kiosk.id, rn1.id)
        assert result is not None
        assert result.distance > 0
        assert result.node_ids[0] == kiosk.id
        assert result.node_ids[-1] == rn1.id

    def test_unreachable(self, session: Session, small_campus: dict):
        isolated = Node(graph_type=GraphType.OUTDOOR, label="nowhere", x=0, y=0)
        session.add(isolated)
        session.flush()
        result = dijkstra(session, small_campus["kiosk"].id, isolated.id)
        assert result is None

    def test_same_node(self, session: Session, small_campus: dict):
        kiosk = small_campus["kiosk"]
        result = dijkstra(session, kiosk.id, kiosk.id)
        assert result is not None
        assert result.distance == 0.0
        assert result.node_ids == [kiosk.id]


class TestComputeRoute:
    def test_route_has_segments(self, session: Session, small_campus: dict):
        kiosk = small_campus["kiosk"]
        rn1 = small_campus["room_nodes"][0]
        result = compute_route(session, kiosk.id, rn1.id)
        assert result is not None
        assert len(result.segments) >= 1
        assert result.total_distance > 0

    def test_cross_building_has_outdoor(self, session: Session, small_campus: dict):
        rn1 = small_campus["room_nodes"][0]  # C1
        rn4 = small_campus["room_nodes"][3]  # D3
        result = compute_route(session, rn1.id, rn4.id)
        assert result is not None
        seg_types = [s.segment_type for s in result.segments]
        assert "outdoor" in seg_types

    def test_unreachable_returns_none(self, session: Session, small_campus: dict):
        isolated = Node(graph_type=GraphType.OUTDOOR, label="nowhere", x=0, y=0)
        session.add(isolated)
        session.flush()
        result = compute_route(session, small_campus["kiosk"].id, isolated.id)
        assert result is None

    def test_segment_distances_sum(self, session: Session, small_campus: dict):
        kiosk = small_campus["kiosk"]
        rn4 = small_campus["room_nodes"][3]
        result = compute_route(session, kiosk.id, rn4.id)
        assert result is not None
        seg_total = sum(s.distance for s in result.segments)
        assert abs(seg_total - result.total_distance) < 1e-6

    def test_nodes_dict_populated(self, session: Session, small_campus: dict):
        kiosk = small_campus["kiosk"]
        rn1 = small_campus["room_nodes"][0]
        result = compute_route(session, kiosk.id, rn1.id)
        assert result is not None
        # Every node in segments should be in the nodes dict
        for seg in result.segments:
            for nid in seg.node_ids:
                assert nid in result.nodes
