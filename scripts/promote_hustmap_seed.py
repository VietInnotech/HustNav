#!/usr/bin/env python3
"""Promote latest extracted HUSTMAP snapshot as PoC seed baseline."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_LATEST = ROOT / "data" / "hustmap" / "raw" / "latest"
SEED_DIR = ROOT / "data" / "seed" / "hustmap_full_map"


def _safe_link(target: Path, link_path: Path) -> None:
    if link_path.exists() or link_path.is_symlink():
        link_path.unlink()
    rel_target = os.path.relpath(target, link_path.parent)
    link_path.symlink_to(rel_target)


def main() -> None:
    if not RAW_LATEST.exists():
        raise SystemExit("No latest snapshot found at data/hustmap/raw/latest")

    SEED_DIR.mkdir(parents=True, exist_ok=True)

    _safe_link(RAW_LATEST, SEED_DIR / "snapshot")
    _safe_link(RAW_LATEST / "map", SEED_DIR / "map")
    _safe_link(RAW_LATEST / "api", SEED_DIR / "api")
    _safe_link(RAW_LATEST / "manifest.json", SEED_DIR / "manifest.json")

    print("Promoted latest HUSTMAP snapshot as seed baseline:")
    print(f"- snapshot -> {SEED_DIR / 'snapshot'}")
    print(f"- map -> {SEED_DIR / 'map'}")
    print(f"- api -> {SEED_DIR / 'api'}")


if __name__ == "__main__":
    main()
