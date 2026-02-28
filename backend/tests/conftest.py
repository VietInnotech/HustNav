"""Shared pytest fixtures for backend tests.

Uses an in-memory SQLite database so tests are fast, isolated, and don't
require a running PostgreSQL instance.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from geoalchemy2 import Geometry
from sqlalchemy import create_engine, event
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session

from backend.app.models import Building, Edge, Facility, Floor, Node, Room
from backend.app.models.base import Base
from backend.app.models.node import GraphType

# ── SQLite compatibility for GeoAlchemy2 ──────────────────────────
#
# GeoAlchemy2 Geometry columns require SpatiaLite extension on SQLite for:
#   1. DDL: CREATE TABLE with geometry(POINT,4326) column type
#   2. DML: INSERT with GeomFromEWKT() bind expression
#   3. Admin: RecoverGeometryColumn() table registration
#
# Since tests use SQLite without SpatiaLite (for speed and portability),
# we override all three pathways.


@compiles(Geometry, "sqlite")
def _compile_geometry_sqlite(type_, compiler, **kw):
    """Compile Geometry as TEXT for SQLite DDL."""
    return "TEXT"


def _noop(*_args, **_kwargs):
    """No-op replacement for GeoAlchemy2 DDL handlers on SQLite."""


# ── Engine and session fixtures ────────────────────────────────────


@pytest.fixture()
def engine():
    """In-memory SQLite engine with all tables created."""
    eng = create_engine(
        "sqlite://",
        echo=False,
        connect_args={"check_same_thread": False},
    )

    # SQLite doesn't enforce FK by default
    @event.listens_for(eng, "connect")
    def _set_sqlite_pragma(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Temporarily neutralize Geometry bind_expression and column_expression
    # so INSERT/SELECT don't call GeomFromEWKT() or ST_AsEWKB().
    _orig_bind = Geometry.bind_expression
    _orig_col = Geometry.column_expression
    Geometry.bind_expression = lambda self, bindvalue: bindvalue
    Geometry.column_expression = lambda self, col: col

    # Patch GeoAlchemy2 SQLite dialect to skip SpatiaLite-dependent DDL.
    _ga2_sqlite = "geoalchemy2.admin.dialects.sqlite"
    with (
        patch(f"{_ga2_sqlite}.before_create", _noop),
        patch(f"{_ga2_sqlite}.after_create", _noop),
        patch(f"{_ga2_sqlite}.before_drop", _noop),
        patch(f"{_ga2_sqlite}.after_drop", _noop),
        patch(f"{_ga2_sqlite}.reflect_geometry_column", _noop),
    ):
        Base.metadata.create_all(eng)

    yield eng

    # Restore original Geometry behavior.
    Geometry.bind_expression = _orig_bind
    Geometry.column_expression = _orig_col
    eng.dispose()


@pytest.fixture()
def session(engine):
    """Scoped session that rolls back after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    sess = Session(bind=connection)

    yield sess

    sess.close()
    if transaction.is_active:
        transaction.rollback()
    connection.close()


# ── Small campus fixture ──────────────────────────────────────────


@pytest.fixture()
def small_campus(session: Session) -> dict:
    """Populate a minimal campus with 2 buildings, 3 floors, 4 rooms,
    1 parking, and a small outdoor path network (5 outdoor nodes).

    Returns a dict of created objects for easy access in tests.
    """
    # Buildings
    b1 = Building(
        name="C1",
        code="C1",
        display_name="C1 Building",
        name_vi="Tòa C1",
        name_en="C1 Building",
        type="academic",
        coordinate_lat=21.005,
        coordinate_lon=105.845,
        total_floor=2,
    )
    b2 = Building(
        name="D3",
        code="D3",
        display_name="D3 Building",
        name_vi="Tòa D3",
        name_en="D3 Building",
        type="academic",
        coordinate_lat=21.006,
        coordinate_lon=105.846,
        total_floor=1,
    )
    session.add_all([b1, b2])
    session.flush()

    # Floors
    b1_f1 = Floor(building_id=b1.id, level=1)
    b1_f2 = Floor(building_id=b1.id, level=2)
    b2_f1 = Floor(building_id=b2.id, level=1)
    session.add_all([b1_f1, b1_f2, b2_f1])
    session.flush()

    # Rooms
    r1 = Room(
        building_id=b1.id,
        floor_id=b1_f1.id,
        room_code="101",
        name_vi="Phòng 101",
        name_en="Room 101",
    )
    r2 = Room(
        building_id=b1.id,
        floor_id=b1_f1.id,
        room_code="102",
        name_vi="Phòng 102",
        name_en="Room 102",
    )
    r3 = Room(
        building_id=b1.id,
        floor_id=b1_f2.id,
        room_code="201",
        name_vi="Phòng 201",
        name_en="Room 201",
    )
    r4 = Room(
        building_id=b2.id,
        floor_id=b2_f1.id,
        room_code="D301",
        name_vi="Phòng D301",
        name_en="Room D301",
    )
    session.add_all([r1, r2, r3, r4])
    session.flush()

    # Parking
    p1 = Facility(
        type="parking",
        label_vi="Bãi đỗ 1",
        label_en="Parking 1",
        coordinate_lat=21.0055,
        coordinate_lon=105.8455,
    )
    session.add(p1)
    session.flush()

    # Outdoor path nodes (5-node chain)
    o1 = Node(graph_type=GraphType.OUTDOOR, label="path", x=105.844, y=21.004)
    o2 = Node(graph_type=GraphType.OUTDOOR, label="path", x=105.845, y=21.005)
    o3 = Node(graph_type=GraphType.OUTDOOR, label="path", x=105.846, y=21.005)
    o4 = Node(graph_type=GraphType.OUTDOOR, label="path", x=105.846, y=21.006)
    o5 = Node(graph_type=GraphType.OUTDOOR, label="path", x=105.847, y=21.006)
    session.add_all([o1, o2, o3, o4, o5])
    session.flush()

    # Outdoor edges (chain: o1-o2-o3-o4-o5)
    session.add_all(
        [
            Edge(
                from_node_id=o1.id, to_node_id=o2.id, weight=120.0, bidirectional=True
            ),
            Edge(from_node_id=o2.id, to_node_id=o3.id, weight=80.0, bidirectional=True),
            Edge(
                from_node_id=o3.id, to_node_id=o4.id, weight=110.0, bidirectional=True
            ),
            Edge(from_node_id=o4.id, to_node_id=o5.id, weight=90.0, bidirectional=True),
        ]
    )

    # Entrance nodes
    e1 = Node(
        graph_type=GraphType.ENTRANCE,
        label="Entrance: C1",
        x=105.845,
        y=21.005,
        building_id=b1.id,
    )
    e2 = Node(
        graph_type=GraphType.ENTRANCE,
        label="Entrance: D3",
        x=105.846,
        y=21.006,
        building_id=b2.id,
    )
    session.add_all([e1, e2])
    session.flush()

    # Snap entrances to outdoor
    session.add_all(
        [
            Edge(from_node_id=e1.id, to_node_id=o2.id, weight=5.0, bidirectional=True),
            Edge(from_node_id=e2.id, to_node_id=o4.id, weight=5.0, bidirectional=True),
        ]
    )

    # Kiosk
    kiosk = Node(graph_type=GraphType.KIOSK, label="Kiosk (main)", x=105.844, y=21.004)
    session.add(kiosk)
    session.flush()
    session.add(
        Edge(from_node_id=kiosk.id, to_node_id=o1.id, weight=10.0, bidirectional=True)
    )

    # Indoor topology for B1
    vt1 = Node(
        graph_type=GraphType.VERTICAL_TRANSIT,
        label="Stairs: C1",
        x=105.8451,
        y=21.0051,
        building_id=b1.id,
    )
    session.add(vt1)
    session.flush()
    session.add(
        Edge(from_node_id=e1.id, to_node_id=vt1.id, weight=3.0, bidirectional=True)
    )

    h1_1 = Node(
        graph_type=GraphType.HALLWAY,
        label="C1 F1 Hallway",
        x=105.845,
        y=21.00502,
        floor_id=b1_f1.id,
        building_id=b1.id,
    )
    h1_2 = Node(
        graph_type=GraphType.HALLWAY,
        label="C1 F2 Hallway",
        x=105.845,
        y=21.00504,
        floor_id=b1_f2.id,
        building_id=b1.id,
    )
    session.add_all([h1_1, h1_2])
    session.flush()

    session.add_all(
        [
            Edge(
                from_node_id=vt1.id, to_node_id=h1_1.id, weight=5.0, bidirectional=True
            ),
            Edge(
                from_node_id=vt1.id, to_node_id=h1_2.id, weight=20.0, bidirectional=True
            ),
            Edge(
                from_node_id=e1.id, to_node_id=h1_1.id, weight=5.0, bidirectional=True
            ),
        ]
    )

    # Room nodes for B1
    rn1 = Node(
        graph_type=GraphType.ROOM,
        label="Room: 101",
        x=105.84501,
        y=21.00503,
        floor_id=b1_f1.id,
        building_id=b1.id,
    )
    rn2 = Node(
        graph_type=GraphType.ROOM,
        label="Room: 102",
        x=105.84502,
        y=21.00503,
        floor_id=b1_f1.id,
        building_id=b1.id,
    )
    rn3 = Node(
        graph_type=GraphType.ROOM,
        label="Room: 201",
        x=105.84501,
        y=21.00505,
        floor_id=b1_f2.id,
        building_id=b1.id,
    )
    session.add_all([rn1, rn2, rn3])
    session.flush()

    session.add_all(
        [
            Edge(
                from_node_id=h1_1.id, to_node_id=rn1.id, weight=20.0, bidirectional=True
            ),
            Edge(
                from_node_id=h1_1.id, to_node_id=rn2.id, weight=20.0, bidirectional=True
            ),
            Edge(
                from_node_id=h1_2.id, to_node_id=rn3.id, weight=20.0, bidirectional=True
            ),
        ]
    )

    r1.node_id = rn1.id
    r2.node_id = rn2.id
    r3.node_id = rn3.id

    # Indoor topology for B2 (single floor)
    vt2 = Node(
        graph_type=GraphType.VERTICAL_TRANSIT,
        label="Stairs: D3",
        x=105.8461,
        y=21.0061,
        building_id=b2.id,
    )
    session.add(vt2)
    session.flush()
    session.add(
        Edge(from_node_id=e2.id, to_node_id=vt2.id, weight=3.0, bidirectional=True)
    )

    h2_1 = Node(
        graph_type=GraphType.HALLWAY,
        label="D3 F1 Hallway",
        x=105.846,
        y=21.00602,
        floor_id=b2_f1.id,
        building_id=b2.id,
    )
    session.add(h2_1)
    session.flush()

    session.add_all(
        [
            Edge(
                from_node_id=vt2.id, to_node_id=h2_1.id, weight=5.0, bidirectional=True
            ),
            Edge(
                from_node_id=e2.id, to_node_id=h2_1.id, weight=5.0, bidirectional=True
            ),
        ]
    )

    rn4 = Node(
        graph_type=GraphType.ROOM,
        label="Room: D301",
        x=105.84601,
        y=21.00603,
        floor_id=b2_f1.id,
        building_id=b2.id,
    )
    session.add(rn4)
    session.flush()
    session.add(
        Edge(from_node_id=h2_1.id, to_node_id=rn4.id, weight=20.0, bidirectional=True)
    )

    r4.node_id = rn4.id

    # Parking node
    pn = Node(
        graph_type=GraphType.PARKING, label="Parking: Bãi đỗ 1", x=105.8455, y=21.0055
    )
    session.add(pn)
    session.flush()
    session.add(
        Edge(from_node_id=pn.id, to_node_id=o3.id, weight=15.0, bidirectional=True)
    )
    p1.node_id = pn.id

    session.flush()

    return {
        "buildings": [b1, b2],
        "floors": [b1_f1, b1_f2, b2_f1],
        "rooms": [r1, r2, r3, r4],
        "facilities": [p1],
        "outdoor_nodes": [o1, o2, o3, o4, o5],
        "entrance_nodes": [e1, e2],
        "kiosk": kiosk,
        "hallway_nodes": [h1_1, h1_2, h2_1],
        "room_nodes": [rn1, rn2, rn3, rn4],
        "vt_nodes": [vt1, vt2],
        "parking_nodes": [pn],
    }
