"""Tests for SQLAlchemy models and DB constraints."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models import Building, Edge, Floor, Node, Room
from backend.app.models.node import GraphType


class TestBuildingModel:
    def test_create_building(self, session: Session):
        b = Building(name="Test", code="T1", display_name="Test Building", type="academic")
        session.add(b)
        session.flush()
        assert b.id is not None
        assert b.name == "Test"

    def test_building_coordinates(self, session: Session):
        b = Building(
            name="B", code="B1", coordinate_lat=21.005, coordinate_lon=105.845,
        )
        session.add(b)
        session.flush()
        loaded = session.get(Building, b.id)
        assert abs(loaded.coordinate_lat - 21.005) < 1e-6
        assert abs(loaded.coordinate_lon - 105.845) < 1e-6


class TestFloorModel:
    def test_create_floor(self, session: Session):
        b = Building(name="B", code="B1")
        session.add(b)
        session.flush()
        f = Floor(building_id=b.id, level=1)
        session.add(f)
        session.flush()
        assert f.id is not None

    def test_unique_building_level(self, session: Session):
        b = Building(name="B", code="B1")
        session.add(b)
        session.flush()
        session.add(Floor(building_id=b.id, level=1))
        session.flush()
        session.add(Floor(building_id=b.id, level=1))
        with pytest.raises(IntegrityError):
            session.flush()


class TestNodeEdge:
    def test_create_node(self, session: Session):
        n = Node(graph_type=GraphType.OUTDOOR, label="test", x=105.0, y=21.0)
        session.add(n)
        session.flush()
        assert n.id is not None

    def test_create_edge(self, session: Session):
        n1 = Node(graph_type=GraphType.OUTDOOR, label="a", x=1.0, y=2.0)
        n2 = Node(graph_type=GraphType.OUTDOOR, label="b", x=1.1, y=2.1)
        session.add_all([n1, n2])
        session.flush()
        e = Edge(from_node_id=n1.id, to_node_id=n2.id, weight=100.0, bidirectional=True)
        session.add(e)
        session.flush()
        assert e.id is not None
        assert e.weight == 100.0

    def test_edge_requires_valid_nodes(self, session: Session):
        e = Edge(from_node_id=999, to_node_id=998, weight=1.0, bidirectional=True)
        session.add(e)
        with pytest.raises(IntegrityError):
            session.flush()


class TestRoomNodeLink:
    def test_room_node_fk(self, session: Session, small_campus: dict):
        rooms = small_campus["rooms"]
        assert rooms[0].node_id is not None
        assert rooms[0].node_id == small_campus["room_nodes"][0].id
