"""Public read-only API endpoints.

All routes in this module are unauthenticated, read-only, and safe
for exposure on the public API surface (APP_MODE=public).

Implements:
- FR-01  Unified Search
- FR-02  Destination Resolution
- FR-03  Route Generation
- FR-04  Map Rendering support (floor info)
- FR-09  Public Web Experience
- FR-10  Public API Delivery
"""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.app.dependencies import get_db
from backend.app.models.building import Building
from backend.app.models.data_version import DataVersion
from backend.app.models.facility import Facility
from backend.app.models.floor import Floor
from backend.app.models.node import Node
from backend.app.models.room import Room
from backend.app.schemas import (
    BuildingDetail,
    BuildingSummary,
    DatasetManifestResponse,
    FacilityResponse,
    FloorSummary,
    RoomResponse,
    RouteErrorResponse,
    RouteNodeStep,
    RouteRequest,
    RouteResponse,
    RouteSegment,
    SearchResponse,
    SearchResultItem,
)
from backend.app.services.routing import compute_route
from backend.app.services.search import search as search_service

router = APIRouter(prefix="/api/v1", tags=["public"])


# ── Buildings ───────────────────────────────────────────────────


@router.get("/buildings", response_model=list[BuildingSummary])
def list_buildings(
    db: Session = Depends(get_db),
    type: str | None = Query(None, description="Filter by building type"),
) -> list[BuildingSummary]:
    """List all buildings, optionally filtered by type."""
    stmt = select(Building).order_by(Building.name)
    if type:
        stmt = stmt.where(Building.type == type)
    buildings = db.execute(stmt).scalars().all()
    return [BuildingSummary.model_validate(b) for b in buildings]


@router.get("/buildings/geojson")
def buildings_geojson(db: Session = Depends(get_db)) -> JSONResponse:
    """Return all buildings with coordinates as a GeoJSON FeatureCollection.

    Used by the web map to render interactive building markers.
    Only includes buildings that have valid coordinates.
    """
    buildings = db.execute(select(Building).order_by(Building.name)).scalars().all()
    features = []
    for b in buildings:
        if b.coordinate_lat is None or b.coordinate_lon is None:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [b.coordinate_lon, b.coordinate_lat],
                },
                "properties": {
                    "id": b.id,
                    "name": b.name,
                    "code": b.code,
                    "name_vi": b.name_vi,
                    "name_en": b.name_en,
                    "display_name": b.display_name,
                    "type": b.type,
                    "total_floor": b.total_floor,
                },
            }
        )
    return JSONResponse(
        content={"type": "FeatureCollection", "features": features},
        headers={"Cache-Control": "public, max-age=300"},
    )


@router.get("/buildings/{building_id}", response_model=BuildingDetail)
def get_building(building_id: int, db: Session = Depends(get_db)) -> BuildingDetail:
    """Get building detail with its floors."""
    building = db.get(Building, building_id)
    if not building:
        raise HTTPException(status_code=404, detail="Building not found")
    floors = (
        db.execute(
            select(Floor).where(Floor.building_id == building_id).order_by(Floor.level)
        )
        .scalars()
        .all()
    )
    detail = BuildingDetail.model_validate(building)
    detail.floors = [FloorSummary.model_validate(f) for f in floors]
    return detail


# ── Rooms ───────────────────────────────────────────────────────


@router.get("/rooms", response_model=list[RoomResponse])
def list_rooms(
    db: Session = Depends(get_db),
    building_id: int | None = Query(None, description="Filter by building"),
    floor_id: int | None = Query(None, description="Filter by floor"),
) -> list[RoomResponse]:
    """List rooms, optionally filtered by building and/or floor."""
    stmt = select(Room).order_by(Room.room_code)
    if building_id is not None:
        stmt = stmt.where(Room.building_id == building_id)
    if floor_id is not None:
        stmt = stmt.where(Room.floor_id == floor_id)
    rooms = db.execute(stmt).scalars().all()
    return [RoomResponse.model_validate(r) for r in rooms]


@router.get("/rooms/{room_id}", response_model=RoomResponse)
def get_room(room_id: int, db: Session = Depends(get_db)) -> RoomResponse:
    """Get a single room by ID."""
    room = db.get(Room, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    return RoomResponse.model_validate(room)


# ── Facilities ──────────────────────────────────────────────────


@router.get("/facilities", response_model=list[FacilityResponse])
def list_facilities(
    db: Session = Depends(get_db),
    type: str | None = Query(None, description="Filter by facility type"),
) -> list[FacilityResponse]:
    """List facilities, optionally filtered by type."""
    stmt = select(Facility).order_by(Facility.type)
    if type:
        stmt = stmt.where(Facility.type == type)
    facilities = db.execute(stmt).scalars().all()
    return [FacilityResponse.model_validate(f) for f in facilities]


@router.get("/facilities/geojson")
def facilities_geojson(db: Session = Depends(get_db)) -> JSONResponse:
    """Return all facilities with coordinates as a GeoJSON FeatureCollection.

    Used by the web map to render interactive facility markers.
    Only includes facilities that have valid coordinates.
    """
    facilities = db.execute(select(Facility).order_by(Facility.type)).scalars().all()
    features = []
    for f in facilities:
        if f.coordinate_lat is None or f.coordinate_lon is None:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [f.coordinate_lon, f.coordinate_lat],
                },
                "properties": {
                    "id": f.id,
                    "type": f.type,
                    "label_vi": f.label_vi,
                    "label_en": f.label_en,
                    "display_name": f.display_name,
                    "open_hours": f.open_hours,
                    "node_id": f.node_id,
                },
            }
        )
    return JSONResponse(
        content={"type": "FeatureCollection", "features": features},
        headers={"Cache-Control": "public, max-age=300"},
    )


@router.get("/facilities/{facility_id}", response_model=FacilityResponse)
def get_facility(facility_id: int, db: Session = Depends(get_db)) -> FacilityResponse:
    """Get a single facility by ID."""
    fac = db.get(Facility, facility_id)
    if not fac:
        raise HTTPException(status_code=404, detail="Facility not found")
    return FacilityResponse.model_validate(fac)


# ── Search ──────────────────────────────────────────────────────


@router.get("/search", response_model=SearchResponse)
def unified_search(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(20, ge=1, le=100, description="Max results"),
    db: Session = Depends(get_db),
) -> SearchResponse:
    """Bilingual search across buildings, rooms, and facilities (FR-01)."""
    hits = search_service(db, q, limit=limit)
    return SearchResponse(
        query=q,
        results=[
            SearchResultItem(
                entity_type=h.entity_type,
                entity_id=h.entity_id,
                label=h.label,
                label_secondary=h.label_secondary,
                building_name=h.building_name,
                floor_level=h.floor_level,
                node_id=h.node_id,
                score=h.score,
            )
            for h in hits
        ],
        total=len(hits),
    )


# ── Routing ─────────────────────────────────────────────────────


@router.post(
    "/route",
    response_model=RouteResponse,
    responses={
        404: {"model": RouteErrorResponse, "description": "No route found"},
        422: {"description": "Invalid node IDs"},
    },
)
def calculate_route(
    body: RouteRequest,
    db: Session = Depends(get_db),
) -> RouteResponse:
    """Compute shortest route between two graph nodes (FR-03).

    Returns segmented route (outdoor + indoor floors) for map rendering.
    If no valid route exists, returns 404 with structured error (FR-07 error handling).
    """
    # Validate node existence
    start_node = db.get(Node, body.start_node_id)
    if not start_node:
        raise HTTPException(
            status_code=422,
            detail=f"Start node {body.start_node_id} not found",
        )
    end_node = db.get(Node, body.end_node_id)
    if not end_node:
        raise HTTPException(
            status_code=422,
            detail=f"End node {body.end_node_id} not found",
        )

    result = compute_route(db, body.start_node_id, body.end_node_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No route found between the specified nodes",
        )

    # Build response
    segments = []
    for seg in result.segments:
        seg_nodes = []
        for nid in seg.node_ids:
            node = result.nodes[nid]
            seg_nodes.append(
                RouteNodeStep(
                    node_id=node.id,
                    x=node.x,
                    y=node.y,
                    graph_type=node.graph_type.value
                    if hasattr(node.graph_type, "value")
                    else str(node.graph_type),
                    label=node.label,
                    floor_id=node.floor_id,
                    building_id=node.building_id,
                )
            )
        segments.append(
            RouteSegment(
                segment_type=seg.segment_type,
                building_id=seg.building_id,
                floor_id=seg.floor_id,
                floor_level=seg.floor_level,
                nodes=seg_nodes,
                distance=seg.distance,
            )
        )

    return RouteResponse(
        start_node_id=result.start_node_id,
        end_node_id=result.end_node_id,
        total_distance=result.total_distance,
        segments=segments,
        node_count=len(result.nodes),
    )


# ── Dataset Manifest ────────────────────────────────────────────


@router.get("/datasets/current", response_model=DatasetManifestResponse)
def get_current_dataset(
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Return the latest dataset version for kiosk sync checks (FR-07).

    Supports ETag / If-None-Match conditional requests so kiosk manifest
    polling returns 304 Not Modified when no new version exists.
    """
    latest = db.execute(
        select(DataVersion).order_by(desc(DataVersion.created_at)).limit(1)
    ).scalar_one_or_none()
    if not latest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No dataset version published yet",
        )

    # ETag is a hash of version + checksum (stable, unique per publish)
    etag_raw = f"{latest.version}:{latest.checksum}"
    etag = f'"{hashlib.sha256(etag_raw.encode()).hexdigest()[:16]}"'

    # Check If-None-Match
    if_none_match = request.headers.get("if-none-match")
    if if_none_match and if_none_match == etag:
        return JSONResponse(status_code=304, content=None, headers={"ETag": etag})

    body = DatasetManifestResponse(
        version=latest.version,
        checksum=latest.checksum,
        created_at=latest.created_at,
        notes=latest.notes,
    )
    return JSONResponse(
        content=body.model_dump(mode="json"),
        headers={
            "ETag": etag,
            "Cache-Control": "no-cache",  # must revalidate, but may store
        },
    )
