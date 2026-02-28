"""Package map assets into PMTiles format and build artifact metadata.

Converts existing raw tile directories into a single campus.pmtiles file
using the official pmtiles Python library (spec v3 compliant).
Also collects style/sprite references for the dataset bundle.

Usage:
    PYTHONPATH=. python scripts/package_map_assets.py [--tile-dir DIR] [--output DIR] [--version TAG]
"""

from __future__ import annotations

import argparse
import glob
import gzip
import hashlib
import json
import logging
import math
import os
from datetime import datetime, timezone
from pathlib import Path

from pmtiles.convert import Compression, TileType, zxy_to_tileid
from pmtiles.writer import write as pmtiles_write

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

DEFAULT_TILE_DIR = "data/hustmap/raw/latest/map/tiles/map26maptiler"
DEFAULT_OUTPUT = "data/maps"


def _sha256_file(path: str) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_tiles(tile_dir: str) -> list[dict]:
    """Collect all .pbf tiles with their z/x/y metadata."""
    tiles = []
    for pbf_path in sorted(glob.glob(os.path.join(tile_dir, "*", "*", "*.pbf"))):
        parts = Path(pbf_path).parts
        try:
            z = int(parts[-3])
            x = int(parts[-2])
            y = int(parts[-1].replace(".pbf", ""))
            size = os.path.getsize(pbf_path)
            if size > 0:
                tiles.append({"z": z, "x": x, "y": y, "path": pbf_path, "size": size})
        except (ValueError, IndexError):
            continue
    return tiles


def build_pmtiles_simple(tile_dir: str, output_path: str) -> dict:
    """Build a PMTiles v3 spec-compliant archive from raw .pbf tiles.

    Uses the official pmtiles Python library Writer API which produces
    archives with proper header, directory, and tile data sections per
    the PMTiles v3 specification.

    Returns artifact metadata dict.
    """
    tiles = _collect_tiles(tile_dir)
    if not tiles:
        log.warning("No tiles found in %s", tile_dir)
        return {}

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Determine zoom range for metadata
    zooms = {t["z"] for t in tiles}
    min_zoom = min(zooms)
    max_zoom = max(zooms)

    # Compute bounds from tile z/x/y
    min_lon, min_lat = float("inf"), float("inf")
    max_lon, max_lat = float("-inf"), float("-inf")
    for t in tiles:
        n = 2 ** t["z"]
        lon_w = t["x"] / n * 360.0 - 180.0
        lon_e = (t["x"] + 1) / n * 360.0 - 180.0
        lat_n = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * t["y"] / n))))
        lat_s = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (t["y"] + 1) / n))))
        min_lon = min(min_lon, lon_w)
        max_lon = max(max_lon, lon_e)
        min_lat = min(min_lat, lat_s)
        max_lat = max(max_lat, lat_n)

    center_lon = (min_lon + max_lon) / 2
    center_lat = (min_lat + max_lat) / 2

    # Write using the official PMTiles writer.
    # For MVT tiles, store tile payloads gzip-compressed.
    with pmtiles_write(output_path) as writer:
        for t in tiles:
            tile_id = zxy_to_tileid(t["z"], t["x"], t["y"])
            with open(t["path"], "rb") as tf:
                data = tf.read()
            if data[0:2] != b"\x1f\x8b":
                data = gzip.compress(data)
            writer.write_tile(tile_id, data)

        # Header keys follow the pmtiles Python writer contract.
        header = {
            "tile_type": TileType.MVT,
            "tile_compression": Compression.GZIP,
            "min_lon_e7": int(min_lon * 1e7),
            "min_lat_e7": int(min_lat * 1e7),
            "max_lon_e7": int(max_lon * 1e7),
            "max_lat_e7": int(max_lat * 1e7),
            "center_lon_e7": int(center_lon * 1e7),
            "center_lat_e7": int(center_lat * 1e7),
            "center_zoom": min_zoom,
        }
        metadata = {
            "name": "HustNav Campus",
            "description": "Campus vector tiles for HustNav navigation",
            "format": "pbf",
            "minzoom": str(min_zoom),
            "maxzoom": str(max_zoom),
            "bounds": f"{min_lon},{min_lat},{max_lon},{max_lat}",
            "center": f"{center_lon},{center_lat},{min_zoom}",
        }
        writer.finalize(header, metadata)

    total_size = os.path.getsize(output_path)
    checksum = _sha256_file(output_path)

    log.info(
        "PMTiles v3 archive: %d tiles, %s bytes, checksum=%s",
        len(tiles),
        total_size,
        checksum[:16],
    )

    return {
        "file": os.path.basename(output_path),
        "path": output_path,
        "tile_count": len(tiles),
        "size": total_size,
        "checksum": checksum,
    }


def collect_style_assets(raw_dir: str) -> list[dict]:
    """Collect map style and sprite asset references."""
    assets = []
    # Try both singular (actual snapshot layout) and plural (legacy) paths
    for style_name in ("style", "styles"):
        style_dir = os.path.join(raw_dir, "map", style_name)
        if os.path.isdir(style_dir):
            for fname in sorted(os.listdir(style_dir)):
                fpath = os.path.join(style_dir, fname)
                if os.path.isfile(fpath):
                    assets.append(
                        {
                            "type": "style",
                            "file": fname,
                            "size": os.path.getsize(fpath),
                            "checksum": _sha256_file(fpath),
                        }
                    )
            break  # found it, stop searching

    for sprite_name in ("sprite", "sprites"):
        sprite_dir = os.path.join(raw_dir, "map", sprite_name)
        if os.path.isdir(sprite_dir):
            for fname in sorted(os.listdir(sprite_dir)):
                fpath = os.path.join(sprite_dir, fname)
                if os.path.isfile(fpath):
                    assets.append(
                        {
                            "type": "sprite",
                            "file": fname,
                            "size": os.path.getsize(fpath),
                            "checksum": _sha256_file(fpath),
                        }
                    )
            break  # found it, stop searching

    return assets


def package_assets(
    tile_dir: str,
    output_dir: str,
    version: str,
    raw_dir: str | None = None,
) -> dict:
    """Package all map assets and return artifact metadata."""
    os.makedirs(output_dir, exist_ok=True)

    result: dict = {
        "version": version,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "pmtiles": {},
        "styles": [],
        "sprites": [],
        "raw_tiles": {"dir": tile_dir, "preserved": True},
    }

    # Build PMTiles archive
    pmtiles_path = os.path.join(output_dir, "campus.pmtiles")
    result["pmtiles"] = build_pmtiles_simple(tile_dir, pmtiles_path)

    # Collect style/sprite refs
    if raw_dir and os.path.isdir(raw_dir):
        style_assets = collect_style_assets(raw_dir)
        result["styles"] = [a for a in style_assets if a["type"] == "style"]
        result["sprites"] = [a for a in style_assets if a["type"] == "sprite"]

    # Write metadata
    meta_path = os.path.join(output_dir, "artifacts.json")
    with open(meta_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    log.info("Asset packaging complete: %s", meta_path)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Package HustNav map assets")
    parser.add_argument(
        "--tile-dir",
        default=DEFAULT_TILE_DIR,
        help="Source tile directory (default: %(default)s)",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help="Output directory for packaged assets (default: %(default)s)",
    )
    parser.add_argument(
        "--version",
        default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        help="Version tag (default: UTC timestamp)",
    )
    parser.add_argument(
        "--raw-dir",
        default="data/hustmap/raw/latest",
        help="Raw snapshot directory for style/sprite collection",
    )
    args = parser.parse_args()

    result = package_assets(
        tile_dir=args.tile_dir,
        output_dir=args.output,
        version=args.version,
        raw_dir=args.raw_dir,
    )

    if result.get("pmtiles"):
        log.info("Done: %d tiles packaged.", result["pmtiles"].get("tile_count", 0))
    else:
        log.warning("No tiles were packaged.")


if __name__ == "__main__":
    main()
