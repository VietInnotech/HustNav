"""Generate placeholder floor-map assets and backfill floor metadata.

Usage:
    PYTHONPATH=. python scripts/generate_floor_placeholders.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

from sqlalchemy import select

from backend.app.db import SessionLocal
from backend.app.models import Building, Floor

DEFAULT_OUTPUT_ROOT = Path("web-app/public/floor-assets")
DEFAULT_URL_PREFIX = "/floor-assets"
DEFAULT_HALF_SPAN_DEG = 0.00015


def _write_svg(path: Path, building: str, level: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <rect x="0" y="0" width="1024" height="1024" fill="#f7f3e9"/>
  <rect x="32" y="32" width="960" height="960" rx="24" fill="#fff" stroke="#1a237e" stroke-width="8"/>
  <text x="512" y="420" text-anchor="middle" font-size="64" fill="#1a237e" font-family="sans-serif">HustNav Placeholder</text>
  <text x="512" y="520" text-anchor="middle" font-size="54" fill="#283593" font-family="sans-serif">{building}</text>
  <text x="512" y="600" text-anchor="middle" font-size="54" fill="#283593" font-family="sans-serif">Floor {level}</text>
</svg>
"""
    path.write_text(svg, encoding="utf-8")


def generate_placeholders(
    output_root: Path = DEFAULT_OUTPUT_ROOT,
    url_prefix: str = DEFAULT_URL_PREFIX,
    half_span_deg: float = DEFAULT_HALF_SPAN_DEG,
) -> dict[str, int]:
    session = SessionLocal()
    written = 0
    updated = 0
    try:
        buildings = {
            b.id: b
            for b in session.execute(select(Building).order_by(Building.id)).scalars().all()
        }
        floors = session.execute(select(Floor).order_by(Floor.id)).scalars().all()
        for floor in floors:
            building = buildings.get(floor.building_id)
            bcode = (building.code if building else None) or f"B{floor.building_id}"
            rel = Path(f"building_{floor.building_id}/floor_{floor.level}.svg")
            abs_path = output_root / rel

            if not abs_path.exists():
                _write_svg(abs_path, bcode, floor.level)
                written += 1

            changed = False
            if not floor.map_asset_path:
                floor.map_asset_path = f"{url_prefix}/{rel.as_posix()}"
                changed = True

            # Backfill overlay bounds from building coordinates.
            lon = building.coordinate_lon if building else None
            lat = building.coordinate_lat if building else None
            if lon is None or lat is None:
                lon, lat = 105.8431, 21.0045

            if floor.overlay_min_lon is None:
                floor.overlay_min_lon = lon - half_span_deg
                changed = True
            if floor.overlay_max_lon is None:
                floor.overlay_max_lon = lon + half_span_deg
                changed = True
            if floor.overlay_min_lat is None:
                floor.overlay_min_lat = lat - half_span_deg
                changed = True
            if floor.overlay_max_lat is None:
                floor.overlay_max_lat = lat + half_span_deg
                changed = True

            if changed:
                updated += 1

        session.commit()
        return {"floors_total": len(floors), "assets_written": written, "rows_updated": updated}
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate placeholder floor assets")
    parser.add_argument(
        "--output-root",
        default=str(DEFAULT_OUTPUT_ROOT),
        help="Filesystem directory for generated floor assets.",
    )
    parser.add_argument(
        "--url-prefix",
        default=DEFAULT_URL_PREFIX,
        help="Public URL prefix stored in floors.map_asset_path.",
    )
    parser.add_argument(
        "--half-span-deg",
        type=float,
        default=DEFAULT_HALF_SPAN_DEG,
        help="Half-width/height of overlay bounds around building coordinate.",
    )
    args = parser.parse_args()

    result = generate_placeholders(
        output_root=Path(args.output_root),
        url_prefix=args.url_prefix,
        half_span_deg=args.half_span_deg,
    )
    print(result)


if __name__ == "__main__":
    main()
