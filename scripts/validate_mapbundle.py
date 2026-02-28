"""Validate a MapBundle v1 directory against the canonical JSON Schema contracts.

Checks performed:
  1. Required files present (manifest.json, buildings.geojson, rooms.geojson,
     facilities.geojson, pathways.geojson, entrances.geojson, floors.json,
     attribution.json).
  2. Each file passes its JSON Schema.
  3. Referential integrity (room.building_id exists in buildings, etc.).
  4. Floor coverage — every building has at least one floor.
  5. Bilingual label completeness — rooms have name_vi and name_en.
  6. Attribution present and valid.

Usage:
    PYTHONPATH=. python scripts/validate_mapbundle.py BUNDLE_DIR [--strict]
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import jsonschema

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

# Resolve relative to repo root so the validator works regardless of cwd.
_REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_DIR = _REPO_ROOT / "data" / "contracts" / "mapbundle-v1"

REQUIRED_FILES = {
    "manifest.json": "manifest.schema.json",
    "buildings.geojson": "buildings.schema.json",
    "rooms.geojson": "rooms.schema.json",
    "facilities.geojson": "facilities.schema.json",
    "pathways.geojson": "pathways.schema.json",
    "entrances.geojson": "entrances.schema.json",
    "floors.json": "floors.schema.json",
    "attribution.json": "attribution.schema.json",
}


def _load_json(path: Path) -> dict | list:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _load_schema(schema_name: str) -> dict:
    path = CONTRACTS_DIR / schema_name
    if not path.exists():
        raise FileNotFoundError(f"Schema not found: {path}")
    return _load_json(path)


def validate_bundle(bundle_dir: str, *, strict: bool = False) -> dict:
    """Validate a MapBundle directory. Returns summary dict."""
    bundle = Path(bundle_dir)
    errors: list[str] = []
    warnings: list[str] = []
    info: list[str] = []

    if not bundle.is_dir():
        errors.append(f"Bundle directory not found: {bundle}")
        return {"errors": errors, "warnings": warnings, "info": info}

    # ── 1. Required files ─────────────────────────────────────
    loaded: dict[str, dict | list] = {}
    for fname, schema_name in REQUIRED_FILES.items():
        fpath = bundle / fname
        if not fpath.exists():
            errors.append(f"Required file missing: {fname}")
            continue

        try:
            data = _load_json(fpath)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            errors.append(f"Failed to parse {fname}: {exc}")
            continue

        loaded[fname] = data

        # ── 2. Schema validation ──────────────────────────────
        try:
            schema = _load_schema(schema_name)
            jsonschema.validate(instance=data, schema=schema)
            info.append(f"Schema OK: {fname}")
        except jsonschema.ValidationError as exc:
            errors.append(f"Schema validation failed for {fname}: {exc.message}")
        except FileNotFoundError as exc:
            warnings.append(f"Schema file missing, skipped validation: {exc}")

    # If core files missing, skip referential checks
    if "buildings.geojson" not in loaded or "rooms.geojson" not in loaded:
        _report(errors, warnings, info)
        return {"errors": errors, "warnings": warnings, "info": info}

    # ── 3. Referential integrity ──────────────────────────────
    building_ids = set()
    for feat in loaded["buildings.geojson"].get("features", []):
        bid = feat.get("properties", {}).get("id")
        if bid is not None:
            building_ids.add(str(bid))
    info.append(f"Buildings: {len(building_ids)} unique IDs.")

    # Rooms -> buildings
    orphan_rooms = 0
    for feat in loaded["rooms.geojson"].get("features", []):
        props = feat.get("properties", {})
        bid = str(props.get("building_id", ""))
        if bid not in building_ids:
            orphan_rooms += 1
    if orphan_rooms:
        errors.append(f"{orphan_rooms} room(s) reference non-existent building_id.")
    else:
        info.append("All rooms reference valid buildings.")

    # Entrances -> buildings
    if "entrances.geojson" in loaded:
        orphan_entrances = 0
        for feat in loaded["entrances.geojson"].get("features", []):
            props = feat.get("properties", {})
            bid = str(props.get("building_id", ""))
            if bid not in building_ids:
                orphan_entrances += 1
        if orphan_entrances:
            errors.append(
                f"{orphan_entrances} entrance(s) reference non-existent building_id."
            )
        else:
            info.append("All entrances reference valid buildings.")

    # Floors -> buildings
    if "floors.json" in loaded:
        orphan_floors = 0
        floor_building_ids = set()
        for fl in loaded["floors.json"].get("floors", []):
            bid = str(fl.get("building_id", ""))
            floor_building_ids.add(bid)
            if bid not in building_ids:
                orphan_floors += 1
        if orphan_floors:
            errors.append(
                f"{orphan_floors} floor(s) reference non-existent building_id."
            )
        else:
            info.append("All floors reference valid buildings.")

        # ── 4. Floor coverage ─────────────────────────────────
        buildings_without_floors = building_ids - floor_building_ids
        if buildings_without_floors:
            msg = f"{len(buildings_without_floors)} building(s) have no floor entries."
            if strict:
                errors.append(msg)
            else:
                warnings.append(msg)
        else:
            info.append("All buildings have floor entries.")

    # ── 5. Bilingual label completeness ───────────────────────
    missing_vi = 0
    missing_en = 0
    total_rooms = len(loaded["rooms.geojson"].get("features", []))
    for feat in loaded["rooms.geojson"].get("features", []):
        props = feat.get("properties", {})
        if not props.get("name_vi"):
            missing_vi += 1
        if not props.get("name_en"):
            missing_en += 1

    if missing_vi or missing_en:
        msg = f"Bilingual coverage: {missing_vi}/{total_rooms} rooms missing name_vi, {missing_en}/{total_rooms} missing name_en."
        if strict:
            errors.append(msg)
        else:
            warnings.append(msg)
    else:
        info.append(f"All {total_rooms} rooms have bilingual labels.")

    # ── 6. Attribution ────────────────────────────────────────
    if "attribution.json" not in loaded:
        errors.append("attribution.json is required but missing.")
    else:
        sources = loaded["attribution.json"].get("sources", [])
        if not sources:
            errors.append("Attribution must contain at least one source entry.")
        else:
            info.append(f"Attribution: {len(sources)} source(s) declared.")

    _report(errors, warnings, info)
    return {"errors": errors, "warnings": warnings, "info": info}


def _report(errors: list[str], warnings: list[str], info: list[str]) -> None:
    for msg in info:
        log.info("  ✓ %s", msg)
    for msg in warnings:
        log.warning("  ⚠ %s", msg)
    for msg in errors:
        log.error("  ✗ %s", msg)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a MapBundle v1 directory")
    parser.add_argument("bundle_dir", help="Path to the MapBundle directory.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings (bilingual gaps, missing floor coverage) as errors.",
    )
    args = parser.parse_args()

    log.info("=== MapBundle v1 Validation: %s ===", args.bundle_dir)
    result = validate_bundle(args.bundle_dir, strict=args.strict)

    if result["errors"]:
        log.error("FAIL: %d error(s).", len(result["errors"]))
        sys.exit(1)

    log.info("PASS: Bundle is valid.")


if __name__ == "__main__":
    main()
