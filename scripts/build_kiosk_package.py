"""Build kiosk delivery package ZIP for a dataset version.

Package contents:
- manifest.json
- kiosk.sqlite
- map assets (campus/basemap pmtiles when available)
- style/sprite assets (when available)
- floor-assets directory

Usage:
    PYTHONPATH=. python scripts/build_kiosk_package.py --version <dataset-version>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from scripts.export_kiosk_sqlite import export_sqlite

DATASETS_BASE = Path("data/datasets")
DEFAULT_RAW = Path("data/hustmap/raw/latest/map")
DEFAULT_WEB_PUBLIC = Path("web-app/public")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_add_file(zipf: zipfile.ZipFile, src: Path, arcname: str) -> None:
    if src.is_file():
        zipf.write(src, arcname=arcname)


def _safe_add_tree(zipf: zipfile.ZipFile, root: Path, prefix: str) -> None:
    if not root.is_dir():
        return
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            zipf.write(p, arcname=f"{prefix}/{rel}")


def build_package(version: str, datasets_base: Path = DATASETS_BASE) -> Path:
    dataset_dir = datasets_base / version
    if not dataset_dir.is_dir():
        raise FileNotFoundError(f"Dataset version not found: {dataset_dir}")

    manifest_path = dataset_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # 1) Export sqlite
    sqlite_path = dataset_dir / "kiosk.sqlite"
    export_sqlite(sqlite_path)

    # 2) Resolve map assets
    artifacts_pmtiles = manifest.get("artifacts", {}).get("pmtiles", {}).get("path")
    campus_pmtiles = Path(artifacts_pmtiles) if artifacts_pmtiles else None
    if not (campus_pmtiles and campus_pmtiles.is_file()):
        campus_pmtiles = DEFAULT_WEB_PUBLIC / "tiles" / "campus.pmtiles"
    basemap_pmtiles = DEFAULT_WEB_PUBLIC / "tiles" / "basemap.pmtiles"

    # 3) Build package zip
    package_path = dataset_dir / "package.zip"
    if package_path.exists():
        package_path.unlink()

    with zipfile.ZipFile(package_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        _safe_add_file(zf, manifest_path, "manifest.json")
        _safe_add_file(zf, sqlite_path, "kiosk.sqlite")

        if campus_pmtiles and campus_pmtiles.is_file():
            _safe_add_file(zf, campus_pmtiles, "map/campus.pmtiles")
        _safe_add_file(zf, basemap_pmtiles, "map/basemap.pmtiles")

        _safe_add_tree(zf, DEFAULT_RAW / "style", "map/style")
        _safe_add_tree(zf, DEFAULT_RAW / "sprite", "map/sprite")
        _safe_add_tree(zf, DEFAULT_WEB_PUBLIC / "fonts", "map/fonts")
        _safe_add_tree(zf, DEFAULT_WEB_PUBLIC / "sprites", "map/sprites")
        _safe_add_tree(zf, DEFAULT_WEB_PUBLIC / "floor-assets", "floor-assets")

    checksum = _sha256(package_path)
    size = package_path.stat().st_size

    # 4) Persist package metadata into manifest
    manifest["kiosk_package"] = {
        "file": "package.zip",
        "checksum": checksum,
        "size": size,
        "built_at": datetime.now(timezone.utc).isoformat(),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5) Copy package into "current" if version is current (helper for local testing)
    current_link = datasets_base / "current"
    if current_link.is_symlink() and current_link.resolve() == dataset_dir.resolve():
        current_dir = current_link.resolve()
        if current_dir != dataset_dir:
            shutil.copy2(package_path, current_dir / "package.zip")

    return package_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build kiosk package zip")
    parser.add_argument("--version", required=True, help="Dataset version tag")
    args = parser.parse_args()
    package = build_package(args.version)
    print(f"Built package: {package} ({package.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
