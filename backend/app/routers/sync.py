"""Private kiosk sync API endpoints.

These routes are intended for kiosk dataset synchronization and are only
exposed when APP_MODE is not "public".
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse

from backend.app.schemas import SyncManifestResponse

router = APIRouter(prefix="/sync", tags=["sync"])

DATASETS_BASE = Path("data/datasets")
CURRENT_LINK = DATASETS_BASE / "current"


def _resolve_version_dir(version: str | None = None) -> Path:
    if version:
        version_dir = (DATASETS_BASE / version).resolve()
    else:
        if not CURRENT_LINK.is_symlink():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active dataset is published",
            )
        version_dir = CURRENT_LINK.resolve()
    if not version_dir.is_dir():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset version not found: {version or 'current'}",
        )
    return version_dir


def _read_manifest(version_dir: Path) -> dict:
    manifest_path = version_dir / "manifest.json"
    if not manifest_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Manifest not found for version {version_dir.name}",
        )
    with open(manifest_path, encoding="utf-8") as f:
        return json.load(f)


def _package_checksum(package_path: Path) -> str:
    hasher = hashlib.sha256()
    with open(package_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


@router.get("/latest", response_model=SyncManifestResponse)
def get_latest_manifest(request: Request) -> JSONResponse:
    """Return latest active package metadata for kiosk sync checks."""
    version_dir = _resolve_version_dir()
    manifest = _read_manifest(version_dir)
    package_path = version_dir / "package.zip"
    if not package_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Package not found for version {version_dir.name}",
        )

    package_checksum = (
        manifest.get("kiosk_package", {}).get("checksum")
        or _package_checksum(package_path)
    )
    etag_raw = f"{manifest['version']}:{manifest['checksum']}:{package_checksum}"
    etag = f"\"{hashlib.sha256(etag_raw.encode()).hexdigest()[:16]}\""

    if request.headers.get("if-none-match") == etag:
        return JSONResponse(status_code=304, content=None, headers={"ETag": etag})

    body = SyncManifestResponse(
        version=manifest["version"],
        checksum=manifest["checksum"],
        created_at=manifest["created_at"],
        notes=manifest.get("notes"),
        package_url=f"/sync/package/{manifest['version']}",
        package_size=package_path.stat().st_size,
        package_checksum=package_checksum,
    )
    return JSONResponse(
        content=body.model_dump(mode="json"),
        headers={"ETag": etag, "Cache-Control": "no-cache"},
    )


@router.get("/package/{version}")
def get_package(version: str) -> FileResponse:
    """Stream package ZIP for the requested dataset version."""
    version_dir = _resolve_version_dir(version)
    package_path = version_dir / "package.zip"
    if not package_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Package not found for version {version}",
        )
    return FileResponse(
        path=package_path,
        media_type="application/zip",
        filename=f"{version}.zip",
    )
