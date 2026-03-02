"""Environment loading utilities for local/runtime configuration.

Loads project-level ``.env`` once, while keeping process-level environment
variables authoritative (no override).
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_ENV_FILE_OVERRIDE = "HUSTNAV_ENV_FILE"


@lru_cache(maxsize=1)
def load_project_env() -> None:
    """Load environment variables from project `.env` exactly once.

    Resolution order:
    1) ``HUSTNAV_ENV_FILE`` if set
    2) Repository root `.env`

    Existing process env vars always win (`override=False`).
    """
    override_path = os.getenv(_ENV_FILE_OVERRIDE)
    env_file = Path(override_path) if override_path else _PROJECT_ROOT / ".env"
    if env_file.is_file():
        load_dotenv(env_file, override=False)
