"""Custom GeoJSON adapter: imports a MapBundle v1 directory into staging.

This adapter reads the canonical file layout:
  manifest.json, buildings.geojson, rooms.geojson, facilities.geojson,
  pathways.geojson, entrances.geojson, floors.json, attribution.json

and produces StagingData for the import pipeline.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from backend.app.map_ingest.base_adapter import BaseAdapter, StagingData

log = logging.getLogger(__name__)


class CustomGeoJSONAdapter(BaseAdapter):
    """Adapter for canonical MapBundle v1 GeoJSON directories."""

    def adapter_name(self) -> str:
        return "custom_geojson"

    def load(self, source_path: str) -> StagingData:
        bundle = Path(source_path)
        if not bundle.is_dir():
            raise FileNotFoundError(f"Bundle directory not found: {bundle}")

        data = StagingData()

        # Manifest
        data.manifest = self._load_json(bundle / "manifest.json")

        # Attribution
        data.attribution = self._load_json(bundle / "attribution.json")

        # Buildings
        buildings_fc = self._load_json(bundle / "buildings.geojson")
        for feat in buildings_fc.get("features", []):
            props = feat.get("properties", {})
            geom = feat.get("geometry")
            coords = geom.get("coordinates") if geom else None
            b = {
                "bundle_id": str(props["id"]),
                "name": props["name"],
                "code": props.get("code"),
                "display_name": props.get("display_name"),
                "type": props.get("building_type"),
                "total_floor": props.get("total_floor"),
                "image_url": props.get("image_url"),
                "source_id": props.get("source_id"),
                "indoor": props.get("indoor"),
            }
            if coords and geom.get("type") == "Point":
                b["coordinate_lon"] = coords[0]
                b["coordinate_lat"] = coords[1]
            data.buildings.append(b)

        # Floors
        floors_data = self._load_json(bundle / "floors.json")
        for fl in floors_data.get("floors", []):
            data.floors.append(
                {
                    "building_bundle_id": str(fl["building_id"]),
                    "level": fl["level"],
                    "name": fl.get("name"),
                    "map_asset_ref": fl.get("map_asset_ref"),
                }
            )

        # Rooms
        rooms_fc = self._load_json(bundle / "rooms.geojson")
        for feat in rooms_fc.get("features", []):
            props = feat.get("properties", {})
            data.rooms.append(
                {
                    "bundle_id": str(props["id"]),
                    "building_bundle_id": str(props["building_id"]),
                    "level": props["level"],
                    "room_code": props.get("room_code"),
                    "name_vi": props.get("name_vi"),
                    "name_en": props.get("name_en"),
                    "type": props.get("room_type"),
                    "capacity": props.get("capacity"),
                    "display_name": props.get("display_name"),
                    "source_id": props.get("source_id"),
                }
            )

        # Facilities
        fac_fc = self._load_json(bundle / "facilities.geojson")
        for feat in fac_fc.get("features", []):
            props = feat.get("properties", {})
            geom = feat.get("geometry")
            coords = geom.get("coordinates") if geom else None
            f: dict[str, Any] = {
                "bundle_id": str(props["id"]),
                "type": props["facility_type"],
                "label_vi": props.get("label_vi"),
                "label_en": props.get("label_en"),
                "display_name": props.get("display_name"),
                "open_hours": props.get("open_hours"),
                "source_id": props.get("source_id"),
            }
            if coords:
                f["coordinate_lon"] = coords[0]
                f["coordinate_lat"] = coords[1]
            data.facilities.append(f)

        # Entrances
        ent_fc = self._load_json(bundle / "entrances.geojson")
        for feat in ent_fc.get("features", []):
            props = feat.get("properties", {})
            geom = feat.get("geometry")
            coords = geom.get("coordinates") if geom else None
            e: dict[str, Any] = {
                "bundle_id": str(props["id"]),
                "building_bundle_id": str(props["building_id"]),
                "label": props.get("label"),
                "level": props.get("level", 1),
            }
            if coords:
                e["coordinate_lon"] = coords[0]
                e["coordinate_lat"] = coords[1]
            data.entrances.append(e)

        # Pathways
        path_fc = self._load_json(bundle / "pathways.geojson")
        for feat in path_fc.get("features", []):
            props = feat.get("properties", {})
            geom = feat.get("geometry", {})
            data.pathways.append(
                {
                    "bundle_id": str(props.get("id", "")),
                    "highway": props.get("highway"),
                    "level": props.get("level"),
                    "building_bundle_id": str(props.get("building_id", "")),
                    "indoor": props.get("indoor"),
                    "weight_factor": props.get("weight_factor"),
                    "geometry": geom,
                }
            )

        log.info("CustomGeoJSON adapter loaded: %s", data.summary)
        return data

    def _load_json(self, path: Path) -> dict:
        if not path.exists():
            raise FileNotFoundError(f"Required file missing: {path}")
        with open(path, encoding="utf-8") as f:
            return json.load(f)
