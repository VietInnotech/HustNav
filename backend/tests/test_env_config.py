from __future__ import annotations

import os

import pytest

from backend.app import db as db_mod
from backend.app import env as env_mod


def test_get_database_url_normalizes_postgresql_scheme(monkeypatch):
    called = False

    def _fake_load() -> None:
        nonlocal called
        called = True

    monkeypatch.setattr(db_mod, "load_project_env", _fake_load)
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/hustnav")

    value = db_mod._get_database_url()

    assert called is True
    assert value == "postgresql+psycopg://user:pass@localhost:5432/hustnav"


def test_get_database_url_preserves_explicit_dialect(monkeypatch):
    monkeypatch.setattr(db_mod, "load_project_env", lambda: None)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/hustnav"
    )

    value = db_mod._get_database_url()

    assert value == "postgresql+psycopg://user:pass@localhost:5432/hustnav"


def test_get_database_url_raises_when_missing(monkeypatch):
    monkeypatch.setattr(db_mod, "load_project_env", lambda: None)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="DATABASE_URL environment variable is not set"):
        db_mod._get_database_url()


def test_load_project_env_respects_override_file(tmp_path, monkeypatch):
    key = "HUSTNAV_TEST_ONLY_ENV_KEY"
    custom_env = tmp_path / "custom.env"
    custom_env.write_text(f"{key}=from-custom-env\n", encoding="utf-8")

    previous = os.environ.get(key)
    os.environ.pop(key, None)

    monkeypatch.setenv("HUSTNAV_ENV_FILE", str(custom_env))
    env_mod.load_project_env.cache_clear()
    env_mod.load_project_env()

    assert os.getenv(key) == "from-custom-env"

    env_mod.load_project_env.cache_clear()
    os.environ.pop(key, None)
    if previous is not None:
        os.environ[key] = previous
