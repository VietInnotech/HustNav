"""Tests for scripts/package_map_assets.py."""

from __future__ import annotations

from pathlib import Path

from pmtiles.reader import MmapSource, Reader

from scripts.package_map_assets import build_pmtiles_simple, collect_style_assets


def test_build_pmtiles_simple_creates_readable_archive(tmp_path: Path) -> None:
    tile_dir = tmp_path / "tiles" / "16" / "52036"
    tile_dir.mkdir(parents=True)
    (tile_dir / "28855.pbf").write_bytes(b"test-mvt-payload")

    output_path = tmp_path / "out" / "campus.pmtiles"
    result = build_pmtiles_simple(str(tmp_path / "tiles"), str(output_path))

    assert output_path.exists()
    assert result["tile_count"] == 1
    assert result["size"] > 0

    with output_path.open("r+b") as f:
        reader = Reader(MmapSource(f))
        header = reader.header()
        metadata = reader.metadata()
        assert header["tile_type"].name == "MVT"
        assert header["tile_compression"].name == "GZIP"
        assert metadata.get("format") == "pbf"


def test_collect_style_assets_prefers_singular_paths(tmp_path: Path) -> None:
    raw = tmp_path / "raw"

    singular_style = raw / "map" / "style"
    plural_style = raw / "map" / "styles"
    singular_style.mkdir(parents=True)
    plural_style.mkdir(parents=True)
    (singular_style / "style_vi.json").write_text("{}", encoding="utf-8")
    (plural_style / "legacy_style.json").write_text("{}", encoding="utf-8")

    singular_sprite = raw / "map" / "sprite"
    plural_sprite = raw / "map" / "sprites"
    singular_sprite.mkdir(parents=True)
    plural_sprite.mkdir(parents=True)
    (singular_sprite / "sprite.json").write_text("{}", encoding="utf-8")
    (plural_sprite / "legacy_sprite.json").write_text("{}", encoding="utf-8")

    assets = collect_style_assets(str(raw))

    style_files = {a["file"] for a in assets if a["type"] == "style"}
    sprite_files = {a["file"] for a in assets if a["type"] == "sprite"}

    assert "style_vi.json" in style_files
    assert "legacy_style.json" not in style_files
    assert "sprite.json" in sprite_files
    assert "legacy_sprite.json" not in sprite_files


def test_collect_style_assets_falls_back_to_plural_paths(tmp_path: Path) -> None:
    raw = tmp_path / "raw"

    style_dir = raw / "map" / "styles"
    sprite_dir = raw / "map" / "sprites"
    style_dir.mkdir(parents=True)
    sprite_dir.mkdir(parents=True)
    (style_dir / "style_en.json").write_text("{}", encoding="utf-8")
    (sprite_dir / "sprite@2x.json").write_text("{}", encoding="utf-8")

    assets = collect_style_assets(str(raw))
    style_files = {a["file"] for a in assets if a["type"] == "style"}
    sprite_files = {a["file"] for a in assets if a["type"] == "sprite"}

    assert "style_en.json" in style_files
    assert "sprite@2x.json" in sprite_files
