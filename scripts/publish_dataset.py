"""Publish a dataset version as the active 'current' bundle.

Implements atomic pointer-swap semantics:
  1. Validate the candidate dataset (manifest checksum, required files).
  2. Back up the current live dataset as 'last-known-good'.
  3. Atomically swap the 'current' symlink to the new version.

If validation fails, the publish is aborted — no pointer change occurs.

Rollback: re-publish from last-known-good or any previous version directory.

Usage:
    PYTHONPATH=. python scripts/publish_dataset.py <version-dir>
    PYTHONPATH=. python scripts/publish_dataset.py --rollback

Layout after publish:
    data/datasets/current     -> <version-dir>   (symlink)
    data/datasets/last-known-good -> <prev-dir>  (symlink, if existed)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import sys
import tempfile
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

DATASETS_BASE = Path("data/datasets")
CURRENT_LINK = DATASETS_BASE / "current"
LKG_LINK = DATASETS_BASE / "last-known-good"

REQUIRED_FILES = [
    "manifest.json",
    "package.zip",
    "entities/buildings.json",
    "entities/floors.json",
    "entities/rooms.json",
    "entities/facilities.json",
    "graph/nodes.json",
    "graph/edges.json",
]


# ------------------------------------------------------------------
# Validation
# ------------------------------------------------------------------


class PublishValidationError(Exception):
    """Raised when the candidate dataset fails pre-publish checks."""


def _hash_directory(dirpath: Path) -> str:
    """SHA-256 of all JSON files in a directory (deterministic order).

    Excludes manifest.json itself — it contains the checksum and is written
    after the hash is computed during build_dataset.py.
    Must match the logic in build_dataset.py exactly.
    """
    h = hashlib.sha256()
    for root, _, files in sorted(os.walk(dirpath)):
        for fname in sorted(files):
            if not fname.endswith(".json"):
                continue
            if fname == "manifest.json":
                continue
            fpath = os.path.join(root, fname)
            with open(fpath, "rb") as f:
                h.update(f.read())
    return h.hexdigest()


def validate_candidate(version_dir: Path) -> dict:
    """Run pre-publish checks on a candidate dataset directory.

    Returns the parsed manifest on success.
    Raises PublishValidationError on any failure.
    """
    errors: list[str] = []

    # 1. Directory exists
    if not version_dir.is_dir():
        raise PublishValidationError(f"Not a directory: {version_dir}")

    # 2. Required files present
    for rel in REQUIRED_FILES:
        if not (version_dir / rel).is_file():
            errors.append(f"Missing required file: {rel}")

    if errors:
        raise PublishValidationError(
            "Required files missing:\n  " + "\n  ".join(errors)
        )

    # 3. Manifest parseable
    manifest_path = version_dir / "manifest.json"
    try:
        with open(manifest_path) as f:
            manifest = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        raise PublishValidationError(f"Cannot read manifest: {exc}") from exc

    # 4. Manifest has required keys
    for key in ("version", "checksum", "created_at", "counts"):
        if key not in manifest:
            errors.append(f"Manifest missing key: {key}")
    if "kiosk_package" not in manifest:
        errors.append("Manifest missing key: kiosk_package")
    if errors:
        raise PublishValidationError(
            "Manifest validation failed:\n  " + "\n  ".join(errors)
        )

    # 5. Checksum integrity
    expected = manifest["checksum"]
    actual = _hash_directory(version_dir)
    if actual != expected:
        raise PublishValidationError(
            f"Checksum mismatch — manifest says {expected[:16]}…, "
            f"computed {actual[:16]}…\n"
            "The dataset may have been modified after build."
        )

    # 6. Non-empty entity counts
    counts = manifest.get("counts", {})
    if counts.get("buildings", 0) == 0:
        errors.append("Zero buildings — empty dataset")
    if counts.get("nodes", 0) == 0:
        errors.append("Zero nodes — no navigation graph")

    # 7. Package checksum parity
    package_path = version_dir / "package.zip"
    package_meta = manifest.get("kiosk_package", {}) if isinstance(manifest, dict) else {}
    expected_package_checksum = package_meta.get("checksum")
    if not expected_package_checksum:
        errors.append("kiosk_package.checksum missing")
    else:
        package_actual = hashlib.sha256(package_path.read_bytes()).hexdigest()
        if package_actual != expected_package_checksum:
            errors.append(
                "package.zip checksum mismatch "
                f"(manifest {expected_package_checksum[:16]}…, computed {package_actual[:16]}…)"
            )
    if errors:
        raise PublishValidationError("Content checks failed:\n  " + "\n  ".join(errors))

    log.info(
        "Validation passed: version=%s checksum=%s…", manifest["version"], expected[:16]
    )
    return manifest


# ------------------------------------------------------------------
# Pointer management
# ------------------------------------------------------------------


def _atomic_symlink(target: Path, link: Path) -> None:
    """Create or replace a symlink atomically using rename.

    Creates a temp symlink in the same directory, then renames
    it over the real link — rename on the same filesystem is atomic
    on Linux.
    """
    link.parent.mkdir(parents=True, exist_ok=True)

    # Use target relative to the link's parent so symlinks are portable
    rel_target = os.path.relpath(target, link.parent)

    tmp_fd, tmp_path = tempfile.mkstemp(dir=str(link.parent), prefix=f".{link.name}.")
    os.close(tmp_fd)
    os.unlink(tmp_path)  # mkstemp creates the file; we need symlink

    os.symlink(rel_target, tmp_path)
    os.rename(tmp_path, str(link))


def _resolve_current() -> Path | None:
    """Return the real directory the 'current' symlink points to, or None."""
    if not CURRENT_LINK.is_symlink():
        return None
    resolved = CURRENT_LINK.resolve()
    if resolved.is_dir():
        return resolved
    return None


def publish(version_dir: Path) -> None:
    """Validate and atomically publish a dataset version."""
    version_dir = version_dir.resolve()
    manifest = validate_candidate(version_dir)

    # Back up current → last-known-good (if current exists and differs)
    prev = _resolve_current()
    if prev is not None and prev != version_dir:
        log.info("Backing up current → last-known-good (%s)", prev.name)
        _atomic_symlink(prev, LKG_LINK)

    # Atomic swap
    _atomic_symlink(version_dir, CURRENT_LINK)
    log.info(
        "Published: current → %s  (version=%s)",
        version_dir.name,
        manifest["version"],
    )


def rollback() -> None:
    """Restore 'current' from 'last-known-good'."""
    if not LKG_LINK.is_symlink():
        log.error("No last-known-good symlink found — nothing to roll back to.")
        sys.exit(1)

    lkg = LKG_LINK.resolve()
    if not lkg.is_dir():
        log.error("last-known-good points to missing dir: %s", lkg)
        sys.exit(1)

    # Validate that last-known-good is still healthy
    validate_candidate(lkg)

    # Swap
    _atomic_symlink(lkg, CURRENT_LINK)
    log.info("Rolled back: current → %s", lkg.name)


# ------------------------------------------------------------------
# CLI
# ------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publish a dataset version atomically, or rollback."
    )
    parser.add_argument(
        "version_dir",
        nargs="?",
        help="Path to the dataset version directory to publish.",
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="Restore 'current' from 'last-known-good'.",
    )
    args = parser.parse_args()

    if args.rollback:
        rollback()
        return

    if not args.version_dir:
        parser.error("Provide a version directory or --rollback.")

    try:
        publish(Path(args.version_dir))
    except PublishValidationError as exc:
        log.error("Publish BLOCKED — validation failed:\n%s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
