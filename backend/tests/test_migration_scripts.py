"""Migration script guardrails.

These tests are lightweight checks to prevent table-name regressions in the
Alembic chain when running from a clean database state.
"""

from __future__ import annotations

from pathlib import Path


def test_settings_rename_migration_exists() -> None:
    migration = Path(
        "backend/alembic/versions/d4e5f6a7b8c9_rename_setting_table_to_settings.py"
    )
    assert migration.is_file()
    text = migration.read_text(encoding="utf-8")
    assert "ALTER TABLE setting RENAME TO settings" in text


def test_floor_overlay_bounds_migration_exists() -> None:
    migration = Path(
        "backend/alembic/versions/e5f6a7b8c9d0_add_floor_overlay_bounds.py"
    )
    assert migration.is_file()
    text = migration.read_text(encoding="utf-8")
    for col in (
        "overlay_min_lon",
        "overlay_min_lat",
        "overlay_max_lon",
        "overlay_max_lat",
    ):
        assert col in text
