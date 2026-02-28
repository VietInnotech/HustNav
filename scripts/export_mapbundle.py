"""Export current database state to a MapBundle v1 directory for QGIS editing.

Produces the canonical file layout:
  manifest.json, buildings.geojson, rooms.geojson, facilities.geojson,
  pathways.geojson, entrances.geojson, floors.json, attribution.json

If a graph seed file exists (data/staging/graph_seed.json), entrance and
pathway data is round-tripped from it.  Otherwise those files are written
as empty FeatureCollections so the bundle remains schema-valid and editable.

Usage:
    PYTHONPATH=. python scripts/export_mapbundle.py OUTPUT_DIR [--name TEXT]
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from backend.app.db import SessionLocal
from backend.app.models import Building, Facility, Floor, Room

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

GRAPH_SEED_PATH = Path("data/staging/graph_seed.json")


# ------------------------------------------------------------------
# GeoJSON helpers
# ------------------------------------------------------------------


def _feature_collection(features: list[dict]) -> dict:
    return {"type": "FeatureCollection", "features": features}


def _point(lon: float | None, lat: float | None) -> dict | None:
    if lon is not None and lat is not None:
        return {"type": "Point", "coordinates": [lon, lat]}
    return None


# ------------------------------------------------------------------
# Entity serializers
# ------------------------------------------------------------------


def _export_buildings(session) -> dict:
    buildings = session.execute(select(Building)).scalars().all()
    features = []
    for b in buildings:
        features.append(
            {
                "type": "Feature",
                "geometry": _point(b.coordinate_lon, b.coordinate_lat),
                "properties": {
                    "id": b.id,
                    "name": b.name,
                    "code": b.code,
                    "display_name": b.display_name,
                    "building_type": b.type,
                    "total_floor": b.total_floor,
                    "image_url": b.image_url,
                    "source_id": b.source_id,
                    "indoor": "yes",
                },
            }
        )
    return _feature_collection(features)


def _export_floors(session) -> dict:
    floors = session.execute(select(Floor)).scalars().all()
    items = []
    for f in floors:
        items.append(
            {
                "building_id": f.building_id,
                "level": f.level,
                "name": f"Floor {f.level}",
                "map_asset_ref": f.map_asset_path,
            }
        )
    return {"floors": items}


def _export_rooms(session) -> dict:
    rooms = session.execute(select(Room)).scalars().all()
    features = []
    for r in rooms:
        # Resolve floor level
        level = None
        if r.floor:
            level = r.floor.level
        features.append(
            {
                "type": "Feature",
                "geometry": None,  # rooms don't have standalone geometry in source
                "properties": {
                    "id": r.id,
                    "building_id": r.building_id,
                    "level": level,
                    "room_code": r.room_code,
                    "name_vi": r.name_vi,
                    "name_en": r.name_en,
                    "room_type": r.type,
                    "capacity": r.capacity,
                    "display_name": r.display_name,
                    "source_id": getattr(r, "source_id", None),
                },
            }
        )
    return _feature_collection(features)


def _export_facilities(session) -> dict:
    facilities = session.execute(select(Facility)).scalars().all()
    features = []
    for f in facilities:
        features.append(
            {
                "type": "Feature",
                "geometry": _point(f.coordinate_lon, f.coordinate_lat),
                "properties": {
                    "id": f.id,
                    "facility_type": f.type,
                    "label_vi": f.label_vi,
                    "label_en": f.label_en,
                    "display_name": f.display_name,
                    "open_hours": f.open_hours,
                    "source_id": f.source_id,
                },
            }
        )
    return _feature_collection(features)


def _export_entrances_from_seed(seed: dict) -> dict:
    """Reconstruct entrances.geojson from graph seed data."""
    features = []
    for i, ent in enumerate(seed.get("entrances", []), start=1):
        lon = ent.get("coordinate_lon")
        lat = ent.get("coordinate_lat")
        features.append(
            {
                "type": "Feature",
                "geometry": _point(lon, lat),
                "properties": {
                    "id": i,
                    "building_id": ent.get("building_id")
                    or ent.get("building_bundle_id"),
                    "label": ent.get("label"),
                    "level": ent.get("level", 1),
                },
            }
        )
    return _feature_collection(features)


def _export_pathways_from_seed(seed: dict) -> dict:
    """Reconstruct pathways.geojson from graph seed data."""
    features = []
    for i, pw in enumerate(seed.get("pathways", []), start=1):
        features.append(
            {
                "type": "Feature",
                "geometry": pw.get("geometry")
                or {"type": "LineString", "coordinates": []},
                "properties": {
                    "id": pw.get("bundle_id") or i,
                    "highway": pw.get("highway"),
                    "level": pw.get("level"),
                    "building_id": pw.get("building_bundle_id"),
                    "indoor": pw.get("indoor"),
                    "weight_factor": pw.get("weight_factor"),
                },
            }
        )
    return _feature_collection(features)


# ------------------------------------------------------------------
# Main export
# ------------------------------------------------------------------


def export_mapbundle(
    output_dir: str, *, bundle_name: str = "Exported MapBundle"
) -> str:
    """Export DB to MapBundle v1 directory. Returns output path."""
    session = SessionLocal()
    try:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)

        # ── manifest.json ──
        manifest = {
            "bundle_version": "1",
            "name": bundle_name,
            "source_provider": "db_export",
            "source_version": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        _write(out / "manifest.json", manifest)

        # ── attribution.json ──
        attribution = {
            "sources": [
                {
                    "name": "HustNav project",
                    "license": "proprietary",
                    "notes": "Exported from HustNav database for editing.",
                },
            ]
        }
        _write(out / "attribution.json", attribution)

        # ── Entity layers ──
        buildings = _export_buildings(session)
        _write(out / "buildings.geojson", buildings)
        log.info("  buildings: %d features", len(buildings["features"]))

        floors = _export_floors(session)
        _write(out / "floors.json", floors)
        log.info("  floors: %d entries", len(floors["floors"]))

        rooms = _export_rooms(session)
        _write(out / "rooms.geojson", rooms)
        log.info("  rooms: %d features", len(rooms["features"]))

        facilities = _export_facilities(session)
        _write(out / "facilities.geojson", facilities)
        log.info("  facilities: %d features", len(facilities["features"]))

        # ── Entrances & pathways (from graph seed if available) ──
        seed: dict = {}
        if GRAPH_SEED_PATH.exists():
            with open(GRAPH_SEED_PATH, encoding="utf-8") as f:
                seed = json.load(f)
            log.info("  graph seed loaded from %s", GRAPH_SEED_PATH)
        else:
            log.warning(
                "  graph seed not found at %s — writing empty entrances/pathways",
                GRAPH_SEED_PATH,
            )

        entrances = _export_entrances_from_seed(seed)
        _write(out / "entrances.geojson", entrances)
        log.info("  entrances: %d features", len(entrances["features"]))

        pathways = _export_pathways_from_seed(seed)
        _write(out / "pathways.geojson", pathways)
        log.info("  pathways: %d features", len(pathways["features"]))

        log.info("MapBundle exported to %s", out)
        return str(out)
    finally:
        session.close()


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ------------------------------------------------------------------
# CLI
# ------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export current DB to a MapBundle v1 directory for QGIS editing."
    )
    parser.add_argument(
        "output_dir",
        help="Output directory for the MapBundle (e.g. data/bundles/campus-v1).",
    )
    parser.add_argument(
        "--name",
        default="Exported MapBundle",
        help="Human-readable bundle name for manifest.json.",
    )
    args = parser.parse_args()

    log.info("=== MapBundle Export ===")
    export_mapbundle(args.output_dir, bundle_name=args.name)
    log.info("Done. Open the output directory in QGIS to edit layers.")


if __name__ == "__main__":
    main()
