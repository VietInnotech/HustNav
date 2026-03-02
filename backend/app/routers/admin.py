"""Admin-only endpoints (protected by JWT auth).

All routes here require a valid admin Bearer token.
Enforces AGENTS.md invariant 6: "Admin surfaces require authentication."

Implements FR-06:
- Import pipeline trigger
- Graph generation and validation
- Dataset build, publish, rollback
- Dataset version/status queries
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.auth import require_admin
from backend.app.dependencies import get_db
from backend.app.models.data_version import DataVersion
from backend.app.models.setting import Setting
from backend.app.schemas import (
    DatasetBuildRequest,
    DatasetBuildResponse,
    DatasetPublishRequest,
    DatasetPublishResponse,
    DatasetStatusResponse,
    DatasetVersionResponse,
    GraphGenerateRequest,
    GraphGenerateResponse,
    GraphValidateResponse,
    ImportRequest,
    ImportResponse,
    SettingResponse,
    SettingUpdateRequest,
)

log = logging.getLogger(__name__)

DATASETS_BASE = Path("data/datasets")

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


@router.get("/ping")
def admin_ping(admin: str = Depends(require_admin)) -> dict[str, str]:
    """Simple authenticated ping for admin health verification."""
    return {"status": "ok", "admin": admin}


# ── Import Pipeline ────────────────────────────────────────────


@router.post("/import", response_model=ImportResponse)
def trigger_import(body: ImportRequest, admin: str = Depends(require_admin)) -> ImportResponse:
    """Trigger the map data import pipeline.

    Wraps scripts/import_mapbundle.py logic as an API endpoint.
    Directus Flows can call this to orchestrate imports.
    """
    from backend.app.map_ingest.import_pipeline import (
        ImportPipeline,
        ImportValidationError,
    )

    # Select adapter
    if body.adapter == "hustmap":
        from backend.app.map_ingest.hustmap_adapter import HustmapAdapter

        adapter = HustmapAdapter()
    elif body.adapter == "custom":
        from backend.app.map_ingest.custom_geojson_adapter import CustomGeoJSONAdapter

        adapter = CustomGeoJSONAdapter()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown adapter: {body.adapter}. Use 'hustmap' or 'custom'.",
        )

    pipeline = ImportPipeline(adapter)

    try:
        result = pipeline.run(body.source_path, dry_run=body.dry_run)
        return ImportResponse(
            status=result.get("status", "activated"),
            counts=result.get("counts", {}),
        )
    except ImportValidationError as exc:
        return ImportResponse(
            status="error",
            errors=exc.errors if hasattr(exc, "errors") else [str(exc)],
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source not found: {exc}",
        ) from exc
    except Exception as exc:
        log.exception("Import failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Import failed: {exc}",
        ) from exc


# ── Graph Operations ───────────────────────────────────────────


@router.post("/graph/generate", response_model=GraphGenerateResponse)
def trigger_graph_generate(
    body: GraphGenerateRequest | None = None,
    admin: str = Depends(require_admin),
) -> GraphGenerateResponse:
    """Trigger navigation graph generation from tile data.

    Wraps scripts/generate_nav_graph.py logic as an API endpoint.
    """
    from scripts.generate_nav_graph import run_graph_generation

    params = body or GraphGenerateRequest()

    try:
        result = run_graph_generation(
            tile_dir=params.tile_dir,
            zoom=params.zoom,
            kiosk_lat=params.kiosk_lat,
            kiosk_lon=params.kiosk_lon,
            snap_radius=params.snap_radius,
        )
        return GraphGenerateResponse(
            status="completed",
            total_nodes=result.get("total_nodes", 0),
            total_edges=result.get("total_edges", 0),
            details=result,
        )
    except Exception as exc:
        log.exception("Graph generation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Graph generation failed: {exc}",
        ) from exc


@router.post("/graph/validate", response_model=GraphValidateResponse)
def trigger_graph_validate(
    admin: str = Depends(require_admin),
) -> GraphValidateResponse:
    """Trigger navigation graph validation.

    Wraps scripts/validate_graph.py logic as an API endpoint.
    """
    from scripts.validate_graph import run_validation

    try:
        result = run_validation(fail_on_warn=False)
        has_errors = result.get("errors", 0) > 0
        return GraphValidateResponse(
            status="fail" if has_errors else "pass",
            errors=result.get("errors", 0),
            warnings=result.get("warnings", 0),
            nodes=result.get("nodes", 0),
            edges=result.get("edges", 0),
            checks=result,
        )
    except Exception as exc:
        log.exception("Graph validation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Graph validation failed: {exc}",
        ) from exc


# ── Dataset Build / Publish / Rollback ─────────────────────────


@router.post("/dataset/build", response_model=DatasetBuildResponse)
def trigger_dataset_build(
    body: DatasetBuildRequest | None = None,
    admin: str = Depends(require_admin),
) -> DatasetBuildResponse:
    """Build a versioned dataset bundle from current DB state.

    Wraps scripts/build_dataset.py logic as an API endpoint.
    """
    from scripts.build_dataset import build_dataset

    params = body or DatasetBuildRequest()
    version = params.version or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    try:
        out_dir = build_dataset(
            version,
            source_provider=params.source_provider,
            source_version=params.source_version,
        )
        try:
            from scripts.build_kiosk_package import build_package

            build_package(version)
        except Exception as pkg_exc:  # pragma: no cover - best effort in endpoint
            log.warning(
                "Kiosk package build skipped/failed for %s: %s",
                version,
                pkg_exc,
            )
        # Read manifest for counts
        manifest_path = Path(out_dir) / "manifest.json"
        counts: dict[str, int] = {}
        if manifest_path.is_file():
            with open(manifest_path) as f:
                manifest = json.load(f)
                counts = manifest.get("counts", {})

        return DatasetBuildResponse(
            status="built",
            version=version,
            output_dir=out_dir,
            counts=counts,
        )
    except Exception as exc:
        log.exception("Dataset build failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Dataset build failed: {exc}",
        ) from exc


@router.post("/dataset/publish", response_model=DatasetPublishResponse)
def trigger_dataset_publish(
    body: DatasetPublishRequest,
    admin: str = Depends(require_admin),
) -> DatasetPublishResponse:
    """Publish a built dataset version as the active 'current' bundle.

    Wraps scripts/publish_dataset.py logic.
    """
    from scripts.publish_dataset import PublishValidationError, publish

    version_dir = DATASETS_BASE / body.version
    if not version_dir.is_dir():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset version directory not found: {version_dir}",
        )

    try:
        publish(version_dir)
        return DatasetPublishResponse(
            status="published",
            version=body.version,
            message=f"Dataset {body.version} is now current.",
        )
    except PublishValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        log.exception("Dataset publish failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Dataset publish failed: {exc}",
        ) from exc


@router.post("/dataset/rollback", response_model=DatasetPublishResponse)
def trigger_dataset_rollback(
    admin: str = Depends(require_admin),
) -> DatasetPublishResponse:
    """Rollback to the last-known-good dataset version.

    Wraps scripts/publish_dataset.py rollback logic.
    """
    from scripts.publish_dataset import PublishValidationError, rollback

    try:
        rollback()
        # Read which version is now current
        current_link = DATASETS_BASE / "current"
        current_version = current_link.resolve().name if current_link.is_symlink() else "unknown"
        return DatasetPublishResponse(
            status="rolled_back",
            version=current_version,
            message="Rolled back to last-known-good.",
        )
    except PublishValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except SystemExit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No last-known-good version available for rollback.",
        )
    except Exception as exc:
        log.exception("Dataset rollback failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Rollback failed: {exc}",
        ) from exc


# ── Dataset Status ─────────────────────────────────────────────


@router.get("/dataset/status", response_model=DatasetStatusResponse)
def get_dataset_status(
    db: Session = Depends(get_db),
    admin: str = Depends(require_admin),
) -> DatasetStatusResponse:
    """Get current dataset status: active version, LKG, and version history."""
    # Read symlink pointers
    current_link = DATASETS_BASE / "current"
    lkg_link = DATASETS_BASE / "last-known-good"

    current_version = None
    current_checksum = None
    lkg_version = None

    if current_link.is_symlink():
        current_dir = current_link.resolve()
        current_version = current_dir.name
        manifest_path = current_dir / "manifest.json"
        if manifest_path.is_file():
            with open(manifest_path) as f:
                manifest = json.load(f)
                current_checksum = manifest.get("checksum")

    if lkg_link.is_symlink():
        lkg_version = lkg_link.resolve().name

    # Fetch version history from DB
    versions = db.execute(
        select(DataVersion).order_by(desc(DataVersion.created_at))
    ).scalars().all()

    return DatasetStatusResponse(
        current_version=current_version,
        current_checksum=current_checksum,
        last_known_good=lkg_version,
        versions=[DatasetVersionResponse.model_validate(v) for v in versions],
    )


@router.get("/dataset/versions", response_model=list[DatasetVersionResponse])
def list_dataset_versions(
    db: Session = Depends(get_db),
    admin: str = Depends(require_admin),
) -> list[DatasetVersionResponse]:
    """List all dataset versions recorded in the database."""
    versions = db.execute(
        select(DataVersion).order_by(desc(DataVersion.created_at))
    ).scalars().all()
    return [DatasetVersionResponse.model_validate(v) for v in versions]


# ── Settings Management ────────────────────────────────────────

# Default settings seeded on first read if table is empty
_DEFAULT_SETTINGS = {
    "kiosk_origin_node_id": ("1", "Fixed kiosk start node ID for routing"),
    "sync_interval_hours": ("6", "Hours between kiosk periodic sync checks"),
    "rate_limit_rpm": ("60", "Public API rate limit: requests per minute per IP"),
}


@router.get("/settings", response_model=list[SettingResponse])
def list_settings(
    db: Session = Depends(get_db),
    admin: str = Depends(require_admin),
) -> list[SettingResponse]:
    """List all operational settings."""
    _ensure_defaults(db)
    rows = db.execute(select(Setting).order_by(Setting.key)).scalars().all()
    return [SettingResponse.model_validate(r) for r in rows]


@router.put("/settings", response_model=list[SettingResponse])
def update_settings(
    body: SettingUpdateRequest,
    db: Session = Depends(get_db),
    admin: str = Depends(require_admin),
) -> list[SettingResponse]:
    """Update one or more settings by key.

    Keys that do not exist are created; existing keys are overwritten.
    """
    _ensure_defaults(db)
    updated: list[Setting] = []
    for key, value in body.settings.items():
        row = db.get(Setting, key)
        if row:
            row.value = value
        else:
            row = Setting(key=key, value=value)
            db.add(row)
        updated.append(row)
    db.commit()
    for r in updated:
        db.refresh(r)
    return [SettingResponse.model_validate(r) for r in updated]


def _ensure_defaults(db: Session) -> None:
    """Seed default settings if table is empty."""
    count = db.execute(select(Setting)).first()
    if count is not None:
        return
    for key, (value, desc) in _DEFAULT_SETTINGS.items():
        db.add(Setting(key=key, value=value, description=desc))
    db.commit()
