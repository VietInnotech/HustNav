"""Ingest hustmap seed data (buildings, rooms, parkings) into the HustNav database.

COMPATIBILITY NOTE: This is the legacy direct-to-DB ingestion script.
The preferred pathway is now:
    python scripts/import_mapbundle.py data/hustmap/raw/latest --adapter hustmap

This script is retained as a backward-compatible alias for the Phase A pipeline.

Reads raw extracted data from data/hustmap/raw/latest/api/ and creates
Building, Floor, Room, and Facility records.

Floor catalog is generated deterministically from:
  max(building.total_floor, max(room.floor_num per building))
ensuring all discovered floors are represented.

Usage:
    PYTHONPATH=. python scripts/ingest_hustmap_seed.py [--data-dir DATA_DIR] [--dry-run]
"""

from __future__ import annotations

import argparse
import glob
import json
import logging
import os
import sys
from pathlib import Path

from sqlalchemy import select

from backend.app.db import SessionLocal
from backend.app.models import Building, Facility, Floor, Room

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

DEFAULT_DATA_DIR = "data/hustmap/raw/latest/api"


def parse_coordinate(coord_str: str | None) -> tuple[float | None, float | None]:
    """Parse 'lat,lon' string into (lat, lon) tuple."""
    if not coord_str:
        return None, None
    parts = coord_str.replace(" ", "").split(",")
    if len(parts) != 2:
        log.warning("  Bad coordinate format: %s", coord_str)
        return None, None
    try:
        return float(parts[0]), float(parts[1])
    except ValueError:
        log.warning("  Non-numeric coordinate: %s", coord_str)
        return None, None


def load_buildings(data_dir: str) -> list[dict]:
    path = os.path.join(data_dir, "buildings", "buildings.json")
    with open(path) as f:
        return json.load(f)


def load_rooms_for_building(data_dir: str, building_source_id: int) -> list[dict]:
    path = os.path.join(data_dir, "rooms", f"building_{building_source_id}.json")
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return json.load(f)


def load_all_rooms(data_dir: str) -> dict[int, list[dict]]:
    """Return {building_source_id: [room_dicts]}."""
    result: dict[int, list[dict]] = {}
    room_files = glob.glob(os.path.join(data_dir, "rooms", "building_*.json"))
    for fpath in room_files:
        bid = int(Path(fpath).stem.replace("building_", ""))
        with open(fpath) as f:
            rooms = json.load(f)
        if rooms:
            result[bid] = rooms
    return result


def load_parkings(data_dir: str) -> list[dict]:
    path = os.path.join(data_dir, "parkings", "parkings.json")
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return json.load(f)


def compute_floor_levels(
    building_total_floor: int | None, room_list: list[dict]
) -> list[int]:
    """Deterministically compute all floor levels for a building.

    Uses max(building.total_floor, max(room.floor_num)) to determine
    the highest floor, then creates levels 1..max_floor.
    """
    max_from_building = building_total_floor or 0
    max_from_rooms = max((r.get("floor_num") or 0 for r in room_list), default=0)
    max_floor = max(max_from_building, max_from_rooms)
    if max_floor <= 0:
        # Building with no floor info — create at least floor 1
        return [1]
    return list(range(1, max_floor + 1))


def run_ingestion(data_dir: str, dry_run: bool = False) -> dict:
    """Run the full ingestion pipeline. Returns summary stats."""
    raw_buildings = load_buildings(data_dir)
    all_rooms = load_all_rooms(data_dir)
    raw_parkings = load_parkings(data_dir)

    stats = {
        "buildings_inserted": 0,
        "floors_inserted": 0,
        "rooms_inserted": 0,
        "facilities_inserted": 0,
        "warnings": [],
    }

    session = SessionLocal()
    try:
        # Check for existing data
        existing = session.execute(select(Building.id)).first()
        if existing:
            log.warning(
                "Database already has buildings. Skipping ingestion (idempotent)."
            )
            stats["warnings"].append("Database already populated — skipped.")
            return stats

        # --- Buildings ---
        building_map: dict[int, Building] = {}  # source_id -> ORM Building
        for raw in raw_buildings:
            lat, lon = parse_coordinate(raw.get("coordinate"))
            b = Building(
                source_id=raw["building_id"],
                name=raw["name"],
                code=raw.get("display_name") or raw["name"],
                display_name=raw.get("display_name"),
                type=raw.get("type"),
                coordinate_lat=lat,
                coordinate_lon=lon,
                total_floor=raw.get("total_floor"),
                image_url=raw.get("image"),
            )
            session.add(b)
            building_map[raw["building_id"]] = b

        session.flush()  # Assign IDs
        stats["buildings_inserted"] = len(building_map)
        log.info("Inserted %d buildings.", len(building_map))

        # --- Floors (deterministic catalog) ---
        floor_map: dict[tuple[int, int], Floor] = {}  # (building.id, level) -> Floor
        for source_id, building in building_map.items():
            room_list = all_rooms.get(source_id, [])
            levels = compute_floor_levels(building.total_floor, room_list)
            for level in levels:
                fl = Floor(building_id=building.id, level=level)
                session.add(fl)
                floor_map[(building.id, level)] = fl

        session.flush()
        stats["floors_inserted"] = len(floor_map)
        log.info(
            "Inserted %d floors across %d buildings.", len(floor_map), len(building_map)
        )

        # --- Rooms ---
        bilingual_warnings = []
        for source_id, room_list in all_rooms.items():
            building = building_map.get(source_id)
            if not building:
                stats["warnings"].append(
                    f"Rooms reference unknown building source_id={source_id}"
                )
                continue

            for raw_room in room_list:
                floor_num = raw_room.get("floor_num") or 1
                floor = floor_map.get((building.id, floor_num))
                if not floor:
                    stats["warnings"].append(
                        f"Room {raw_room.get('room_code')} references floor {floor_num} "
                        f"not in catalog for building {building.name}"
                    )
                    continue

                name_en = raw_room.get("name_small")
                name_vi = raw_room.get("name_big")

                # QA: flag missing bilingual labels
                if not name_en and not name_vi:
                    bilingual_warnings.append(
                        f"Room {raw_room.get('room_code')}: both name_en and name_vi missing"
                    )
                elif not name_en:
                    bilingual_warnings.append(
                        f"Room {raw_room.get('room_code')}: name_en (name_small) missing"
                    )

                r = Room(
                    source_id=raw_room.get("room_id"),
                    building_id=building.id,
                    floor_id=floor.id,
                    room_code=raw_room.get("room_code"),
                    name_en=name_en,
                    name_vi=name_vi,
                    type=raw_room.get("type"),
                    capacity=raw_room.get("capacity"),
                    display_name=raw_room.get("display_name"),
                )
                session.add(r)
                stats["rooms_inserted"] += 1

        if bilingual_warnings:
            log.warning(
                "Bilingual label QA: %d rooms with missing translations.",
                len(bilingual_warnings),
            )
            stats["warnings"].extend(bilingual_warnings[:10])  # Keep first 10

        session.flush()
        log.info("Inserted %d rooms.", stats["rooms_inserted"])

        # --- Parkings as Facilities ---
        for raw_p in raw_parkings:
            lat, lon = parse_coordinate(raw_p.get("coordinate"))
            f = Facility(
                source_id=raw_p.get("parking_id"),
                type="PARKING",
                label_vi=raw_p.get("name"),
                label_en=None,  # Parkings only have Vietnamese names in source
                display_name=raw_p.get("display_name"),
                coordinate_lat=lat,
                coordinate_lon=lon,
                open_hours=raw_p.get("open_hour"),
            )
            session.add(f)
            stats["facilities_inserted"] += 1

        log.info("Inserted %d facilities (parkings).", stats["facilities_inserted"])

        if dry_run:
            log.info("DRY RUN — rolling back.")
            session.rollback()
        else:
            session.commit()
            log.info("Committed all data.")

    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    # --- Summary ---
    log.info("=== Ingestion Summary ===")
    log.info("  Buildings: %d", stats["buildings_inserted"])
    log.info("  Floors:    %d", stats["floors_inserted"])
    log.info("  Rooms:     %d", stats["rooms_inserted"])
    log.info("  Facilities:%d", stats["facilities_inserted"])
    if stats["warnings"]:
        log.warning("  Warnings:  %d", len(stats["warnings"]))
        for w in stats["warnings"][:5]:
            log.warning("    - %s", w)

    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Ingest hustmap seed data into HustNav DB"
    )
    parser.add_argument(
        "--data-dir",
        default=DEFAULT_DATA_DIR,
        help=f"Path to raw API data directory (default: {DEFAULT_DATA_DIR})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and validate without committing to DB",
    )
    args = parser.parse_args()

    if not os.path.isdir(args.data_dir):
        log.error("Data directory not found: %s", args.data_dir)
        sys.exit(1)

    stats = run_ingestion(args.data_dir, dry_run=args.dry_run)

    # Validate baseline counts
    if not args.dry_run and stats["buildings_inserted"] > 0:
        expected_buildings = 69
        expected_rooms = 934
        expected_parkings = 16
        ok = True
        if stats["buildings_inserted"] != expected_buildings:
            log.error(
                "BASELINE CHECK FAILED: Expected %d buildings, got %d",
                expected_buildings,
                stats["buildings_inserted"],
            )
            ok = False
        if stats["rooms_inserted"] != expected_rooms:
            log.error(
                "BASELINE CHECK FAILED: Expected %d rooms, got %d",
                expected_rooms,
                stats["rooms_inserted"],
            )
            ok = False
        if stats["facilities_inserted"] != expected_parkings:
            log.error(
                "BASELINE CHECK FAILED: Expected %d parkings, got %d",
                expected_parkings,
                stats["facilities_inserted"],
            )
            ok = False
        if ok:
            log.info(
                "BASELINE CHECKS PASSED: %d buildings, %d rooms, %d parkings.",
                expected_buildings,
                expected_rooms,
                expected_parkings,
            )


if __name__ == "__main__":
    main()
