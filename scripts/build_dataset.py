"""Build a versioned dataset bundle from the current database state.

The bundle is consumed by the Android kiosk (offline) and optionally
by the public web API.

Output structure (under data/datasets/<version>/):
  manifest.json       – version, checksum, timestamp, entity counts,
                         source metadata, artifact references
  entities/
    buildings.json    – all buildings
    floors.json       – all floors
    rooms.json        – all rooms
    facilities.json   – all facilities
  graph/
    nodes.json        – all navigation graph nodes
    edges.json        – all navigation graph edges

Manifest v2 additions (backward-compatible):
  - "source" block with provider, source_version, imported_at
  - "artifacts" block with PMTiles / style / sprite refs and checksums

Usage:
    PYTHONPATH=. python scripts/build_dataset.py [--version TAG] [--source-provider NAME] [--source-version VER] [--artifacts-file PATH]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import shutil
from datetime import datetime, timezone

from sqlalchemy import select

from backend.app.db import SessionLocal
from backend.app.models import Building, Edge, Facility, Floor, Node, Room
from backend.app.models.data_version import DataVersion

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

OUTPUT_BASE = "data/datasets"


def _serialize_buildings(session) -> list[dict]:
    return [
        {
            "id": b.id,
            "name": b.name,
            "code": b.code,
            "display_name": b.display_name,
            "name_vi": b.name_vi,
            "name_en": b.name_en,
            "type": b.type,
            "coordinate_lat": b.coordinate_lat,
            "coordinate_lon": b.coordinate_lon,
            "total_floor": b.total_floor,
            "image_url": b.image_url,
            "source_id": b.source_id,
        }
        for b in session.execute(select(Building).order_by(Building.id)).scalars().all()
    ]


def _serialize_floors(session) -> list[dict]:
    return [
        {
            "id": f.id,
            "building_id": f.building_id,
            "level": f.level,
            "map_asset_path": f.map_asset_path,
            "overlay_min_lon": f.overlay_min_lon,
            "overlay_min_lat": f.overlay_min_lat,
            "overlay_max_lon": f.overlay_max_lon,
            "overlay_max_lat": f.overlay_max_lat,
        }
        for f in session.execute(select(Floor).order_by(Floor.id)).scalars().all()
    ]


def _serialize_rooms(session) -> list[dict]:
    return [
        {
            "id": r.id,
            "building_id": r.building_id,
            "floor_id": r.floor_id,
            "room_code": r.room_code,
            "name_vi": r.name_vi,
            "name_en": r.name_en,
            "type": r.type,
            "capacity": r.capacity,
            "display_name": r.display_name,
            "node_id": r.node_id,
            "source_id": r.source_id,
        }
        for r in session.execute(select(Room).order_by(Room.id)).scalars().all()
    ]


def _serialize_facilities(session) -> list[dict]:
    return [
        {
            "id": f.id,
            "type": f.type,
            "label_vi": f.label_vi,
            "label_en": f.label_en,
            "display_name": f.display_name,
            "coordinate_lat": f.coordinate_lat,
            "coordinate_lon": f.coordinate_lon,
            "open_hours": f.open_hours,
            "node_id": f.node_id,
            "source_id": f.source_id,
        }
        for f in session.execute(select(Facility).order_by(Facility.id)).scalars().all()
    ]


def _serialize_nodes(session) -> list[dict]:
    return [
        {
            "id": n.id,
            "graph_type": n.graph_type.value if n.graph_type else None,
            "label": n.label,
            "x": n.x,
            "y": n.y,
            "floor_id": n.floor_id,
            "building_id": n.building_id,
        }
        for n in session.execute(select(Node).order_by(Node.id)).scalars().all()
    ]


def _serialize_edges(session) -> list[dict]:
    return [
        {
            "id": e.id,
            "from_node_id": e.from_node_id,
            "to_node_id": e.to_node_id,
            "weight": e.weight,
            "bidirectional": e.bidirectional,
        }
        for e in session.execute(select(Edge).order_by(Edge.id)).scalars().all()
    ]


def _write_json(path: str, data: list | dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _hash_directory(dirpath: str) -> str:
    """SHA-256 of all JSON files in a directory (deterministic order).

    Excludes manifest.json — it contains the checksum and is written
    after the hash is computed. Must match publish_dataset.py logic.
    """
    h = hashlib.sha256()
    for root, _, files in sorted(os.walk(dirpath)):
        for fname in sorted(files):
            if not fname.endswith(".json"):
                continue
            if fname == "manifest.json":
                continue
            fpath = os.path.join(root, fname)
            with open(fpath, "rb") as f:
                h.update(f.read())
    return h.hexdigest()


def build_dataset(
    version: str,
    *,
    source_provider: str | None = None,
    source_version: str | None = None,
    artifacts_file: str | None = None,
) -> str:
    """Build dataset and return output directory path."""
    session = SessionLocal()
    try:
        out_dir = os.path.join(OUTPUT_BASE, version)
        if os.path.exists(out_dir):
            log.warning(
                "Output directory %s already exists — removing for clean rebuild.",
                out_dir,
            )
            shutil.rmtree(out_dir)

        # Serialize entities
        buildings = _serialize_buildings(session)
        floors = _serialize_floors(session)
        rooms = _serialize_rooms(session)
        facilities = _serialize_facilities(session)
        nodes = _serialize_nodes(session)
        edges = _serialize_edges(session)

        # Write files
        _write_json(os.path.join(out_dir, "entities", "buildings.json"), buildings)
        _write_json(os.path.join(out_dir, "entities", "floors.json"), floors)
        _write_json(os.path.join(out_dir, "entities", "rooms.json"), rooms)
        _write_json(os.path.join(out_dir, "entities", "facilities.json"), facilities)
        _write_json(os.path.join(out_dir, "graph", "nodes.json"), nodes)
        _write_json(os.path.join(out_dir, "graph", "edges.json"), edges)

        # Compute checksum
        checksum = _hash_directory(out_dir)

        # Build manifest (v2 with source + artifacts blocks)
        manifest = {
            "version": version,
            "checksum": checksum,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "counts": {
                "buildings": len(buildings),
                "floors": len(floors),
                "rooms": len(rooms),
                "facilities": len(facilities),
                "nodes": len(nodes),
                "edges": len(edges),
            },
        }

        # Source metadata (v2)
        if source_provider or source_version:
            manifest["source"] = {
                "provider": source_provider or "unknown",
                "source_version": source_version,
                "imported_at": datetime.now(timezone.utc).isoformat(),
            }

        # Artifact metadata (v2) — loaded from packaging step output
        if artifacts_file and os.path.exists(artifacts_file):
            with open(artifacts_file) as af:
                artifacts_data = json.load(af)
            manifest["artifacts"] = {
                "pmtiles": artifacts_data.get("pmtiles", {}),
                "styles": artifacts_data.get("styles", []),
                "sprites": artifacts_data.get("sprites", []),
                "raw_tiles_preserved": artifacts_data.get("raw_tiles", {}).get(
                    "preserved", False
                ),
            }

        _write_json(os.path.join(out_dir, "manifest.json"), manifest)

        # Record version in DB
        dv = DataVersion(
            version=version,
            checksum=checksum,
            notes=f"Auto-built: {manifest['counts']}",
        )
        session.add(dv)
        session.commit()

        log.info("Dataset built: %s", out_dir)
        log.info("  Checksum: %s", checksum)
        log.info("  Counts: %s", manifest["counts"])

        return out_dir

    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build HustNav dataset bundle")
    parser.add_argument(
        "--version",
        default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        help="Version tag (default: UTC timestamp)",
    )
    parser.add_argument(
        "--source-provider",
        default=None,
        help="Source provider name for manifest v2 (e.g. 'hustmap', 'custom').",
    )
    parser.add_argument(
        "--source-version",
        default=None,
        help="Source version tag for manifest v2.",
    )
    parser.add_argument(
        "--artifacts-file",
        default=None,
        help="Path to artifacts.json from package_map_assets for manifest v2.",
    )
    args = parser.parse_args()

    out = build_dataset(
        args.version,
        source_provider=args.source_provider,
        source_version=args.source_version,
        artifacts_file=args.artifacts_file,
    )
    log.info("Done: %s", out)


if __name__ == "__main__":
    main()
