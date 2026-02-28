"""Pydantic response schemas for the HustNav API.

Provides typed, validated response models for auto-documentation
and contract enforcement. Follows FastAPI response_model convention.
Reference: https://fastapi.tiangolo.com/tutorial/response-model/
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ── Health ──────────────────────────────────────────────────────


class HealthResponse(BaseModel):
    status: str


class ServiceInfoResponse(BaseModel):
    service: str
    status: str


# ── Buildings ───────────────────────────────────────────────────


class FloorSummary(BaseModel):
    """Minimal floor info embedded in building detail."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    level: int
    map_asset_path: str | None = None


class BuildingSummary(BaseModel):
    """Compact building representation for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None = None
    display_name: str | None = None
    name_vi: str | None = None
    name_en: str | None = None
    type: str | None = None
    coordinate_lat: float | None = None
    coordinate_lon: float | None = None
    total_floor: int | None = None


class BuildingDetail(BuildingSummary):
    """Full building with nested floors."""

    floors: list[FloorSummary] = Field(default_factory=list)


# ── Rooms ───────────────────────────────────────────────────────


class RoomResponse(BaseModel):
    """Room record returned by list and detail endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    building_id: int
    floor_id: int | None = None
    room_code: str | None = None
    name_vi: str | None = None
    name_en: str | None = None
    type: str | None = None
    capacity: int | None = None
    display_name: str | None = None
    node_id: int | None = None


# ── Facilities ──────────────────────────────────────────────────


class FacilityResponse(BaseModel):
    """Facility record (parking, gate, etc.)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    label_vi: str | None = None
    label_en: str | None = None
    display_name: str | None = None
    coordinate_lat: float | None = None
    coordinate_lon: float | None = None
    open_hours: str | None = None
    node_id: int | None = None


# ── Search ──────────────────────────────────────────────────────


class SearchResultItem(BaseModel):
    """A single search result with entity context."""

    entity_type: str = Field(
        ..., description="One of: building, room, facility"
    )
    entity_id: int
    label: str = Field(..., description="Primary display label")
    label_secondary: str | None = Field(
        None, description="Secondary label (other language)"
    )
    building_name: str | None = None
    floor_level: int | None = None
    node_id: int | None = Field(
        None, description="Routable graph node; null if not linked"
    )
    score: float = Field(
        ..., description="Relevance score (higher = better match)"
    )


class SearchResponse(BaseModel):
    """Ranked list of search results."""

    query: str
    results: list[SearchResultItem]
    total: int


# ── Routing ─────────────────────────────────────────────────────


class RouteRequest(BaseModel):
    """Request body for route calculation."""

    start_node_id: int = Field(..., description="Origin graph node ID")
    end_node_id: int = Field(..., description="Destination graph node ID")


class RouteNodeStep(BaseModel):
    """A single node along the computed route."""

    node_id: int
    x: float
    y: float
    graph_type: str
    label: str | None = None
    floor_id: int | None = None
    building_id: int | None = None


class RouteSegment(BaseModel):
    """A contiguous segment of the route (outdoor or one floor)."""

    segment_type: str = Field(
        ..., description="outdoor | indoor"
    )
    building_id: int | None = None
    floor_id: int | None = None
    floor_level: int | None = None
    nodes: list[RouteNodeStep]
    distance: float = Field(..., description="Segment weight sum")


class RouteResponse(BaseModel):
    """Complete route from start to end node."""

    start_node_id: int
    end_node_id: int
    total_distance: float
    segments: list[RouteSegment]
    node_count: int


class RouteErrorResponse(BaseModel):
    """Returned when no valid route exists (FR-03 / FR-07 error handling)."""

    detail: str
    start_node_id: int
    end_node_id: int


# ── Dataset / Sync ──────────────────────────────────────────────


class DatasetManifestResponse(BaseModel):
    """Current dataset version info for kiosk sync checks (FR-07)."""

    version: str
    checksum: str
    created_at: datetime
    notes: str | None = None
