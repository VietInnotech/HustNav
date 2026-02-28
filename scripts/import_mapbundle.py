"""Import a MapBundle v1 directory into the HustNav database.

Supports both custom and hustmap adapters. Validates the bundle,
then performs a staged full rebuild of canonical entity tables.

Usage:
    PYTHONPATH=. python scripts/import_mapbundle.py BUNDLE_DIR [--adapter custom|hustmap] [--dry-run]
"""

from __future__ import annotations

import argparse
import logging
import sys

from backend.app.map_ingest.custom_geojson_adapter import CustomGeoJSONAdapter
from backend.app.map_ingest.import_pipeline import ImportPipeline, ImportValidationError

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import a MapBundle v1 into the HustNav database."
    )
    parser.add_argument("bundle_dir", help="Path to the MapBundle v1 directory.")
    parser.add_argument(
        "--adapter",
        choices=["custom", "hustmap"],
        default="custom",
        help="Source adapter to use (default: custom).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate only, do not activate import.",
    )
    args = parser.parse_args()

    # Select adapter
    if args.adapter == "custom":
        adapter = CustomGeoJSONAdapter()
    elif args.adapter == "hustmap":
        # Lazy import to avoid circular deps
        from backend.app.map_ingest.hustmap_adapter import HustmapAdapter

        adapter = HustmapAdapter()
    else:
        log.error("Unknown adapter: %s", args.adapter)
        sys.exit(1)

    pipeline = ImportPipeline(adapter)

    log.info("=== MapBundle Import ===")
    log.info("  Source: %s", args.bundle_dir)
    log.info("  Adapter: %s", adapter.adapter_name())
    log.info("  Dry run: %s", args.dry_run)

    try:
        result = pipeline.run(args.bundle_dir, dry_run=args.dry_run)
        log.info("Import result: %s", result)
    except ImportValidationError as exc:
        log.error("Import blocked by validation errors:")
        for e in exc.errors:
            log.error("  - %s", e)
        sys.exit(1)
    except FileNotFoundError as exc:
        log.error("File not found: %s", exc)
        sys.exit(1)

    log.info("Done.")


if __name__ == "__main__":
    main()
