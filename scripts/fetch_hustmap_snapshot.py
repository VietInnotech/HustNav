#!/usr/bin/env python3
"""Fetch a local snapshot of publicly accessible HUSTMAP data."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

API_BASE = "https://api.hustmap.com/api/v1"
WEB_BASE = "https://hustmap.com"
DEFAULT_BBOX = (105.835, 20.995, 105.853, 21.012)  # west, south, east, north
REQUEST_DELAY_SECONDS = 0.05
MAX_RETRIES = 6


def fetch_bytes(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "HustNavSnapshot/1.0"})

    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = resp.read()
                if REQUEST_DELAY_SECONDS > 0:
                    time.sleep(REQUEST_DELAY_SECONDS)
                return payload
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == MAX_RETRIES - 1:
                raise
            retry_after = e.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                sleep_for = float(retry_after)
            else:
                sleep_for = min(8.0, 0.5 * (2**attempt))
            time.sleep(sleep_for)
        except urllib.error.URLError:
            if attempt == MAX_RETRIES - 1:
                raise
            sleep_for = min(8.0, 0.5 * (2**attempt))
            time.sleep(sleep_for)

    raise RuntimeError(f"Unreachable retry state for URL: {url}")


def fetch_json(url: str, timeout: int = 30) -> Any:
    raw = fetch_bytes(url, timeout=timeout)
    return json.loads(raw.decode("utf-8"))


def write_json(path: pathlib.Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


def write_bytes(path: pathlib.Path, value: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        f.write(value)


def to_abs_url(base: str, maybe_relative: str) -> str:
    return urllib.parse.urljoin(base, maybe_relative)


def lon_to_tile_x(lon: float, zoom: int) -> int:
    n = 2**zoom
    return int(math.floor((lon + 180.0) / 360.0 * n))


def lat_to_tile_y(lat: float, zoom: int) -> int:
    n = 2**zoom
    lat_rad = math.radians(lat)
    y = (1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi) / 2.0 * n
    return int(math.floor(y))


def download_file(url: str, path: pathlib.Path, errors: list[str], timeout: int = 30) -> bool:
    try:
        raw = fetch_bytes(url, timeout=timeout)
    except urllib.error.HTTPError as e:
        errors.append(f"{url} -> HTTP {e.code}")
        return False
    except urllib.error.URLError as e:
        errors.append(f"{url} -> URL error: {e.reason}")
        return False
    except Exception as e:  # pylint: disable=broad-except
        errors.append(f"{url} -> Error: {e}")
        return False

    write_bytes(path, raw)
    return True


def collect_buildings(snapshot_dir: pathlib.Path) -> dict[str, Any]:
    result: dict[str, Any] = {}

    buildings = fetch_json(f"{API_BASE}/buildings?offset=0")
    write_json(snapshot_dir / "api" / "buildings" / "buildings.json", buildings)

    detail_dir = snapshot_dir / "api" / "buildings" / "details"
    rooms_dir = snapshot_dir / "api" / "rooms"

    all_rooms: list[dict[str, Any]] = []

    for building in buildings:
        building_id = building.get("building_id")
        if building_id is None:
            continue

        detail = fetch_json(f"{API_BASE}/buildings/{building_id}")
        write_json(detail_dir / f"{building_id}.json", detail)

        rooms = fetch_json(f"{API_BASE}/rooms/{building_id}?offset=0")
        write_json(rooms_dir / f"building_{building_id}.json", rooms)

        for room in rooms:
            enriched = dict(room)
            enriched["building_id"] = building_id
            all_rooms.append(enriched)

    write_json(snapshot_dir / "api" / "rooms" / "all_rooms.json", all_rooms)

    result["building_count"] = len(buildings)
    result["room_count"] = len(all_rooms)
    return result


def collect_parkings(snapshot_dir: pathlib.Path) -> dict[str, Any]:
    result: dict[str, Any] = {}

    parkings = fetch_json(f"{API_BASE}/parkings?offset=0")
    write_json(snapshot_dir / "api" / "parkings" / "parkings.json", parkings)

    detail_dir = snapshot_dir / "api" / "parkings" / "details"
    for parking in parkings:
        parking_id = parking.get("parking_id")
        if parking_id is None:
            continue
        detail = fetch_json(f"{API_BASE}/parkings/{parking_id}")
        write_json(detail_dir / f"{parking_id}.json", detail)

    result["parking_count"] = len(parkings)
    return result


def collect_style_and_assets(snapshot_dir: pathlib.Path, errors: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}

    style_dir = snapshot_dir / "map" / "style"
    style_vi = fetch_json(f"{WEB_BASE}/api/style?lang=vi")
    style_en = fetch_json(f"{WEB_BASE}/api/style?lang=en")
    write_json(style_dir / "style_vi.json", style_vi)
    write_json(style_dir / "style_en.json", style_en)

    # Sprite assets (if present)
    sprite_base = style_vi.get("sprite")
    if isinstance(sprite_base, str) and sprite_base:
        sprite_abs = to_abs_url(WEB_BASE, sprite_base)
        sprite_dir = snapshot_dir / "map" / "sprite"

        for suffix in (".json", ".png", "@2x.json", "@2x.png"):
            url = f"{sprite_abs}{suffix}"
            download_file(url, sprite_dir / f"sprite{suffix}", errors)

        out["sprite_base"] = sprite_abs

    out["style_vi_layers"] = len(style_vi.get("layers", []))
    out["style_en_layers"] = len(style_en.get("layers", []))

    sources = style_vi.get("sources", {})
    out["sources"] = list(sources.keys())

    return out


def collect_tiles(snapshot_dir: pathlib.Path, bbox: tuple[float, float, float, float], errors: list[str]) -> dict[str, Any]:
    style_vi = fetch_json(f"{WEB_BASE}/api/style?lang=vi")
    sources = style_vi.get("sources", {})

    tiles_meta: list[dict[str, Any]] = []
    total_downloaded = 0
    total_attempted = 0

    west, south, east, north = bbox

    for source_name, src in sources.items():
        if src.get("type") != "vector":
            continue

        templates = src.get("tiles", [])
        min_zoom = int(src.get("minzoom", 0))
        max_zoom = int(src.get("maxzoom", 0))

        source_dir = snapshot_dir / "map" / "tiles" / source_name

        source_attempted = 0
        source_downloaded = 0

        for z in range(min_zoom, max_zoom + 1):
            x_min = lon_to_tile_x(west, z)
            x_max = lon_to_tile_x(east, z)
            y_min = lat_to_tile_y(north, z)
            y_max = lat_to_tile_y(south, z)

            for x in range(x_min, x_max + 1):
                for y in range(y_min, y_max + 1):
                    for template in templates:
                        url = template.replace("{z}", str(z)).replace("{x}", str(x)).replace("{y}", str(y))
                        out_file = source_dir / str(z) / str(x) / f"{y}.pbf"
                        source_attempted += 1
                        if download_file(url, out_file, errors):
                            source_downloaded += 1

        tiles_meta.append(
            {
                "source": source_name,
                "minzoom": min_zoom,
                "maxzoom": max_zoom,
                "templates": templates,
                "attempted": source_attempted,
                "downloaded": source_downloaded,
            }
        )

        total_attempted += source_attempted
        total_downloaded += source_downloaded

    return {
        "bbox": {"west": west, "south": south, "east": east, "north": north},
        "sources": tiles_meta,
        "total_attempted": total_attempted,
        "total_downloaded": total_downloaded,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch a local snapshot of HUSTMAP data")
    parser.add_argument(
        "--output",
        default="data/hustmap/raw",
        help="Base output directory for snapshots (default: data/hustmap/raw)",
    )
    parser.add_argument(
        "--tag",
        default="",
        help="Optional snapshot tag. Defaults to UTC timestamp.",
    )
    args = parser.parse_args()

    tag = args.tag or dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = pathlib.Path(args.output).resolve()
    snapshot_dir = root / tag
    snapshot_dir.mkdir(parents=True, exist_ok=True)

    errors: list[str] = []

    summary: dict[str, Any] = {
        "fetched_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "api_base": API_BASE,
        "web_base": WEB_BASE,
        "snapshot_tag": tag,
    }

    summary["style"] = collect_style_and_assets(snapshot_dir, errors)
    summary["buildings_rooms"] = collect_buildings(snapshot_dir)
    summary["parkings"] = collect_parkings(snapshot_dir)
    summary["tiles"] = collect_tiles(snapshot_dir, DEFAULT_BBOX, errors)

    write_json(snapshot_dir / "manifest.json", summary)

    if errors:
        write_json(snapshot_dir / "errors.json", errors)

    latest_link = root / "latest"
    if latest_link.exists() or latest_link.is_symlink():
        latest_link.unlink()
    os.symlink(snapshot_dir.name, latest_link)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if errors:
        print(f"\nCompleted with {len(errors)} non-fatal download errors. See {snapshot_dir / 'errors.json'}")


if __name__ == "__main__":
    main()
