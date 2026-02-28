"""Hustmap adapter: converts a hustmap raw snapshot into MapBundle v1 staging data.

Reads from data/hustmap/raw/<snapshot>/api/ (buildings, rooms, parkings)
and produces StagingData that follows the same canonical path as the custom adapter.

This replaces the direct-to-DB ingestion in ingest_hustmap_seed.py with
an adapter that feeds into the standard import pipeline.
"""

from __future__ import annotations

import glob
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from backend.app.map_ingest.base_adapter import BaseAdapter, StagingData

log = logging.getLogger(__name__)


class HustmapAdapter(BaseAdapter):
    """Adapter for hustmap raw snapshot data."""

    def adapter_name(self) -> str:
        return "hustmap"

    def load(self, source_path: str) -> StagingData:
        """Load hustmap raw snapshot.

        Args:
            source_path: path to hustmap raw snapshot directory
                         (e.g. data/hustmap/raw/latest).
                         Expected sub-path: api/buildings/, api/rooms/, api/parkings/
        """
        base = Path(source_path)
        api_dir = base / "api"
        if not api_dir.is_dir():
            # Maybe source_path is already the api dir
            if (base / "buildings").is_dir():
                api_dir = base
            else:
                raise FileNotFoundError(
                    f"Hustmap API directory not found at {api_dir} or {base}"
                )

        data = StagingData()

        # Manifest
        data.manifest = {
            "bundle_version": "1",
            "name": "Hustmap Snapshot Import",
            "source_provider": "hustmap",
            "source_version": base.name,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        # Attribution
        data.attribution = {
            "sources": [
                {
                    "name": "hustmap.com",
                    "license": "proprietary",
                    "url": "https://hustmap.com",
                    "notes": "HUST campus map data extracted for navigation purposes.",
                }
            ]
        }

        # Load raw buildings
        raw_buildings = self._load_buildings(api_dir)
        all_rooms = self._load_all_rooms(api_dir)
        raw_parkings = self._load_parkings(api_dir)

        # Convert buildings
        for raw in raw_buildings:
            bid = str(raw["building_id"])
            lat, lon = self._parse_coordinate(raw.get("coordinate"))
            data.buildings.append(
                {
                    "bundle_id": bid,
                    "name": raw["name"],
                    "code": raw.get("display_name") or raw["name"],
                    "display_name": raw.get("display_name"),
                    "type": raw.get("type"),
                    "coordinate_lat": lat,
                    "coordinate_lon": lon,
                    "total_floor": raw.get("total_floor"),
                    "image_url": raw.get("image"),
                    "source_id": raw["building_id"],
                    "indoor": "yes",
                }
            )

        # Compute and convert floors (deterministic catalog)
        for raw in raw_buildings:
            bid = str(raw["building_id"])
            room_list = all_rooms.get(raw["building_id"], [])
            levels = self._compute_floor_levels(raw.get("total_floor"), room_list)
            for level in levels:
                data.floors.append(
                    {
                        "building_bundle_id": bid,
                        "level": level,
                    }
                )

        # Convert rooms
        for src_bid, room_list in all_rooms.items():
            bid = str(src_bid)
            for raw_room in room_list:
                floor_num = raw_room.get("floor_num") or 1
                data.rooms.append(
                    {
                        "bundle_id": str(raw_room.get("room_id", "")),
                        "building_bundle_id": bid,
                        "level": floor_num,
                        "room_code": raw_room.get("room_code"),
                        "name_vi": raw_room.get("name_big"),
                        "name_en": raw_room.get("name_small"),
                        "type": raw_room.get("type"),
                        "capacity": raw_room.get("capacity"),
                        "display_name": raw_room.get("display_name"),
                        "source_id": raw_room.get("room_id"),
                    }
                )

        # Convert parkings as facilities
        for raw_p in raw_parkings:
            lat, lon = self._parse_coordinate(raw_p.get("coordinate"))
            data.facilities.append(
                {
                    "bundle_id": str(raw_p.get("parking_id", "")),
                    "type": "PARKING",
                    "label_vi": raw_p.get("name"),
                    "label_en": None,
                    "display_name": raw_p.get("display_name"),
                    "coordinate_lat": lat,
                    "coordinate_lon": lon,
                    "open_hours": raw_p.get("open_hour"),
                    "source_id": raw_p.get("parking_id"),
                }
            )

        # Generate entrances (one per building with coordinates)
        for b in data.buildings:
            if b.get("coordinate_lat") and b.get("coordinate_lon"):
                data.entrances.append(
                    {
                        "bundle_id": f"entrance_{b['bundle_id']}",
                        "building_bundle_id": b["bundle_id"],
                        "label": f"Entrance: {b['name']}",
                        "level": 1,
                        "coordinate_lon": b["coordinate_lon"],
                        "coordinate_lat": b["coordinate_lat"],
                    }
                )

        log.info("Hustmap adapter loaded: %s", data.summary)
        return data

    def validate_staging(self, data: StagingData) -> list[str]:
        """Hustmap-specific validation."""
        errors = super().validate_staging(data)

        # Check baseline expectations
        if len(data.buildings) < 50:
            errors.append(
                f"Expected ≥50 buildings from hustmap, got {len(data.buildings)}. "
                f"Source may be incomplete."
            )

        return errors

    # ── Internal helpers ──────────────────────────────────────

    @staticmethod
    def _parse_coordinate(coord_str: str | None) -> tuple[float | None, float | None]:
        if not coord_str:
            return None, None
        parts = coord_str.replace(" ", "").split(",")
        if len(parts) != 2:
            return None, None
        try:
            return float(parts[0]), float(parts[1])
        except ValueError:
            return None, None

    @staticmethod
    def _load_buildings(api_dir: Path) -> list[dict]:
        path = api_dir / "buildings" / "buildings.json"
        with open(path) as f:
            return json.load(f)

    @staticmethod
    def _load_all_rooms(api_dir: Path) -> dict[int, list[dict]]:
        result: dict[int, list[dict]] = {}
        room_files = glob.glob(str(api_dir / "rooms" / "building_*.json"))
        for fpath in room_files:
            bid = int(Path(fpath).stem.replace("building_", ""))
            with open(fpath) as f:
                rooms = json.load(f)
            if rooms:
                result[bid] = rooms
        return result

    @staticmethod
    def _load_parkings(api_dir: Path) -> list[dict]:
        path = api_dir / "parkings" / "parkings.json"
        if not path.exists():
            return []
        with open(path) as f:
            return json.load(f)

    @staticmethod
    def _compute_floor_levels(
        building_total_floor: int | None, room_list: list[dict]
    ) -> list[int]:
        max_from_building = building_total_floor or 0
        max_from_rooms = max((r.get("floor_num") or 0 for r in room_list), default=0)
        max_floor = max(max_from_building, max_from_rooms)
        if max_floor <= 0:
            return [1]
        return list(range(1, max_floor + 1))
