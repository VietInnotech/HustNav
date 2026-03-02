"""Export a read-only kiosk SQLite database from authoritative Postgres data.

Usage:
    PYTHONPATH=. python scripts/export_kiosk_sqlite.py --output data/datasets/<version>/kiosk.sqlite
"""

from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path

from sqlalchemy import select

from backend.app.db import SessionLocal
from backend.app.models import Building, Edge, Facility, Floor, Node, Room


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        PRAGMA journal_mode=WAL;
        PRAGMA synchronous=NORMAL;

        CREATE TABLE buildings (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          code TEXT,
          display_name TEXT,
          name_vi TEXT,
          name_en TEXT,
          type TEXT,
          coordinate_lat REAL,
          coordinate_lon REAL,
          total_floor INTEGER
        );

        CREATE TABLE floors (
          id INTEGER PRIMARY KEY,
          building_id INTEGER NOT NULL,
          level INTEGER NOT NULL,
          map_asset_path TEXT,
          overlay_min_lon REAL,
          overlay_min_lat REAL,
          overlay_max_lon REAL,
          overlay_max_lat REAL
        );

        CREATE TABLE rooms (
          id INTEGER PRIMARY KEY,
          building_id INTEGER NOT NULL,
          floor_id INTEGER,
          room_code TEXT,
          name_vi TEXT,
          name_en TEXT,
          type TEXT,
          capacity INTEGER,
          display_name TEXT,
          node_id INTEGER
        );

        CREATE TABLE facilities (
          id INTEGER PRIMARY KEY,
          type TEXT NOT NULL,
          label_vi TEXT,
          label_en TEXT,
          display_name TEXT,
          coordinate_lat REAL,
          coordinate_lon REAL,
          open_hours TEXT,
          node_id INTEGER
        );

        CREATE TABLE nodes (
          id INTEGER PRIMARY KEY,
          graph_type TEXT NOT NULL,
          label TEXT,
          x REAL NOT NULL,
          y REAL NOT NULL,
          floor_id INTEGER,
          building_id INTEGER
        );

        CREATE TABLE edges (
          id INTEGER PRIMARY KEY,
          from_node_id INTEGER NOT NULL,
          to_node_id INTEGER NOT NULL,
          weight REAL NOT NULL,
          bidirectional INTEGER NOT NULL
        );

        CREATE INDEX ix_rooms_room_code ON rooms(room_code);
        CREATE INDEX ix_rooms_display_name ON rooms(display_name);
        CREATE INDEX ix_rooms_name_vi ON rooms(name_vi);
        CREATE INDEX ix_rooms_name_en ON rooms(name_en);
        CREATE INDEX ix_rooms_node_id ON rooms(node_id);
        CREATE INDEX ix_facilities_type ON facilities(type);
        CREATE INDEX ix_facilities_node_id ON facilities(node_id);
        CREATE INDEX ix_nodes_graph_type ON nodes(graph_type);
        CREATE INDEX ix_edges_from_to ON edges(from_node_id, to_node_id);
        CREATE INDEX ix_floors_building_level ON floors(building_id, level);
        """
    )

    # Optional FTS index for low-latency local search.
    conn.executescript(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS search_index
        USING fts5(entity_type, entity_id UNINDEXED, primary_label, secondary_label, context);
        """
    )


def export_sqlite(output: Path) -> Path:
    if output.exists():
        output.unlink()
    _ensure_parent(output)

    session = SessionLocal()
    conn = sqlite3.connect(output)
    try:
        _create_schema(conn)

        buildings = session.execute(select(Building).order_by(Building.id)).scalars().all()
        floors = session.execute(select(Floor).order_by(Floor.id)).scalars().all()
        rooms = session.execute(select(Room).order_by(Room.id)).scalars().all()
        facilities = (
            session.execute(select(Facility).order_by(Facility.id)).scalars().all()
        )
        nodes = session.execute(select(Node).order_by(Node.id)).scalars().all()
        edges = session.execute(select(Edge).order_by(Edge.id)).scalars().all()

        conn.executemany(
            """
            INSERT INTO buildings (
              id, name, code, display_name, name_vi, name_en, type,
              coordinate_lat, coordinate_lon, total_floor
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    b.id,
                    b.name,
                    b.code,
                    b.display_name,
                    b.name_vi,
                    b.name_en,
                    b.type,
                    b.coordinate_lat,
                    b.coordinate_lon,
                    b.total_floor,
                )
                for b in buildings
            ],
        )

        conn.executemany(
            """
            INSERT INTO floors (
              id, building_id, level, map_asset_path,
              overlay_min_lon, overlay_min_lat, overlay_max_lon, overlay_max_lat
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    f.id,
                    f.building_id,
                    f.level,
                    f.map_asset_path,
                    f.overlay_min_lon,
                    f.overlay_min_lat,
                    f.overlay_max_lon,
                    f.overlay_max_lat,
                )
                for f in floors
            ],
        )

        conn.executemany(
            """
            INSERT INTO rooms (
              id, building_id, floor_id, room_code, name_vi, name_en,
              type, capacity, display_name, node_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    r.id,
                    r.building_id,
                    r.floor_id,
                    r.room_code,
                    r.name_vi,
                    r.name_en,
                    r.type,
                    r.capacity,
                    r.display_name,
                    r.node_id,
                )
                for r in rooms
            ],
        )

        conn.executemany(
            """
            INSERT INTO facilities (
              id, type, label_vi, label_en, display_name,
              coordinate_lat, coordinate_lon, open_hours, node_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    f.id,
                    f.type,
                    f.label_vi,
                    f.label_en,
                    f.display_name,
                    f.coordinate_lat,
                    f.coordinate_lon,
                    f.open_hours,
                    f.node_id,
                )
                for f in facilities
            ],
        )

        conn.executemany(
            """
            INSERT INTO nodes (
              id, graph_type, label, x, y, floor_id, building_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    n.id,
                    n.graph_type.value if hasattr(n.graph_type, "value") else str(n.graph_type),
                    n.label,
                    n.x,
                    n.y,
                    n.floor_id,
                    n.building_id,
                )
                for n in nodes
            ],
        )

        conn.executemany(
            """
            INSERT INTO edges (
              id, from_node_id, to_node_id, weight, bidirectional
            ) VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    e.id,
                    e.from_node_id,
                    e.to_node_id,
                    e.weight,
                    1 if e.bidirectional else 0,
                )
                for e in edges
            ],
        )

        # Search index
        conn.executemany(
            """
            INSERT INTO search_index(entity_type, entity_id, primary_label, secondary_label, context)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    "room",
                    str(r.id),
                    r.display_name or r.name_vi or r.room_code or f"Room {r.id}",
                    r.name_en or "",
                    f"building:{r.building_id} floor:{r.floor_id or ''}",
                )
                for r in rooms
            ]
            + [
                (
                    "building",
                    str(b.id),
                    b.display_name or b.name_vi or b.name,
                    b.name_en or "",
                    b.code or "",
                )
                for b in buildings
            ]
            + [
                (
                    "facility",
                    str(f.id),
                    f.display_name or f.label_vi or f.type,
                    f.label_en or "",
                    f.type,
                )
                for f in facilities
            ],
        )

        conn.commit()
        return output
    finally:
        conn.close()
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Export kiosk sqlite from database")
    parser.add_argument(
        "--output",
        required=True,
        help="Output sqlite path (e.g. data/datasets/<version>/kiosk.sqlite)",
    )
    args = parser.parse_args()

    output = Path(args.output)
    export_sqlite(output)
    print(f"Exported kiosk sqlite: {output} ({os.path.getsize(output)} bytes)")


if __name__ == "__main__":
    main()
