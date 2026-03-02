"""QA gate for floor asset completeness.

Fails if any floor record is missing:
- map_asset_path
- overlay bounds (min/max lon/lat)

Optionally validates that asset files exist on disk.

Usage:
    PYTHONPATH=. python scripts/qa_floor_assets.py --dataset data/datasets/current
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def run_qa(dataset_dir: Path, web_public_root: Path, check_files: bool = True) -> list[str]:
    errors: list[str] = []
    floors_path = dataset_dir / "entities" / "floors.json"
    if not floors_path.is_file():
        return [f"Missing file: {floors_path}"]

    floors = json.loads(floors_path.read_text(encoding="utf-8"))
    for row in floors:
        fid = row.get("id")
        map_path = row.get("map_asset_path")
        if not map_path:
            errors.append(f"Floor {fid}: map_asset_path is missing")
        for key in ("overlay_min_lon", "overlay_min_lat", "overlay_max_lon", "overlay_max_lat"):
            if row.get(key) is None:
                errors.append(f"Floor {fid}: {key} is missing")

        if check_files and map_path:
            rel = map_path.lstrip("/")
            fs_path = web_public_root / rel
            if not fs_path.is_file():
                errors.append(f"Floor {fid}: asset file not found: {fs_path}")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate floor asset coverage in a dataset")
    parser.add_argument("--dataset", required=True, help="Dataset directory path")
    parser.add_argument(
        "--web-public-root",
        default="web-app/public",
        help="Root for resolving map_asset_path file checks",
    )
    parser.add_argument(
        "--skip-file-check",
        action="store_true",
        help="Skip checking that map_asset_path files exist",
    )
    args = parser.parse_args()

    errors = run_qa(
        dataset_dir=Path(args.dataset),
        web_public_root=Path(args.web_public_root),
        check_files=not args.skip_file_check,
    )
    if errors:
        for msg in errors:
            print(f"ERROR: {msg}")
        raise SystemExit(1)

    print("Floor asset QA passed.")


if __name__ == "__main__":
    main()
