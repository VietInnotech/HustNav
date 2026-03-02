"""Fetch and stage Protomaps basemap font/sprite assets for local hosting.

This script downloads the official `protomaps/basemaps-assets` archive and
copies only the files required by the current web style configuration:

- Fonts:
  - Noto Sans Regular
  - Noto Sans Medium
  - Noto Sans Italic
- Sprite flavor:
  - light (+ @2x variants)

Usage:
    PYTHONPATH=. python scripts/fetch_protomaps_assets.py
"""

from __future__ import annotations

import argparse
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ASSET_ARCHIVE_URL = (
    "https://codeload.github.com/protomaps/basemaps-assets/tar.gz/refs/heads/main"
)

DEFAULT_PUBLIC_ROOT = Path("web-app/public")
REQUIRED_FONTS = (
    "Noto Sans Regular",
    "Noto Sans Medium",
    "Noto Sans Italic",
)
REQUIRED_SPRITES = (
    "light.json",
    "light.png",
    "light@2x.json",
    "light@2x.png",
)


def _download_archive(url: str, output: Path) -> None:
    with urllib.request.urlopen(url) as response, open(output, "wb") as target:
        shutil.copyfileobj(response, target)


def _find_extracted_root(temp_dir: Path) -> Path:
    roots = [p for p in temp_dir.iterdir() if p.is_dir()]
    if len(roots) != 1:
        raise RuntimeError("Unexpected archive layout while extracting basemaps-assets")
    return roots[0]


def sync_assets(public_root: Path, archive_url: str = ASSET_ARCHIVE_URL) -> dict[str, int]:
    fonts_target = public_root / "fonts"
    sprites_target = public_root / "sprites"
    fonts_target.mkdir(parents=True, exist_ok=True)
    sprites_target.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="protomaps-assets-") as tmp:
        tmp_path = Path(tmp)
        archive_path = tmp_path / "assets.tar.gz"
        _download_archive(archive_url, archive_path)

        with tarfile.open(archive_path, mode="r:gz") as tar:
            tar.extractall(path=tmp_path)

        extracted_root = _find_extracted_root(tmp_path)
        source_fonts = extracted_root / "fonts"
        source_sprites = extracted_root / "sprites" / "v4"

        copied_fonts = 0
        copied_sprites = 0

        for name in REQUIRED_FONTS:
            src_dir = source_fonts / name
            if not src_dir.is_dir():
                raise FileNotFoundError(f"Missing required font directory in archive: {src_dir}")
            dst_dir = fonts_target / name
            if dst_dir.exists():
                shutil.rmtree(dst_dir)
            shutil.copytree(src_dir, dst_dir)
            copied_fonts += 1

        for filename in REQUIRED_SPRITES:
            src = source_sprites / filename
            if not src.is_file():
                raise FileNotFoundError(f"Missing required sprite file in archive: {src}")
            dst = sprites_target / filename
            shutil.copy2(src, dst)
            copied_sprites += 1

    return {"fonts": copied_fonts, "sprites": copied_sprites}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch Protomaps basemap font/sprite assets for local hosting"
    )
    parser.add_argument(
        "--public-root",
        default=str(DEFAULT_PUBLIC_ROOT),
        help="Path to web public assets root",
    )
    parser.add_argument(
        "--archive-url",
        default=ASSET_ARCHIVE_URL,
        help="Tarball URL for protomaps/basemaps-assets",
    )
    args = parser.parse_args()

    result = sync_assets(public_root=Path(args.public_root), archive_url=args.archive_url)
    print(
        f"Synced Protomaps assets: {result['fonts']} font families, "
        f"{result['sprites']} sprite files"
    )


if __name__ == "__main__":
    main()
