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
    overlay_min_lon: float | None = None
    overlay_min_lat: float | None = None
    overlay_max_lon: float | None = None
    overlay_max_lat: float | None = None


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

    entity_type: str = Field(..., description="One of: building, room, facility")
    entity_id: int
    building_id: int | None = None
    label: str = Field(..., description="Primary display label")
    label_secondary: str | None = Field(
        None, description="Secondary label (other language)"
    )
    building_name: str | None = None
    floor_level: int | None = None
    node_id: int | None = Field(
        None, description="Routable graph node; null if not linked"
    )
    routable: bool = True
    routing_reason: str | None = None
    score: float = Field(..., description="Relevance score (higher = better match)")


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

    segment_type: str = Field(..., description="outdoor | indoor")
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


class NearestNodeResponse(BaseModel):
    """Nearest routable node lookup response."""

    node_id: int
    graph_type: str
    distance_m: float
    x: float
    y: float


# ── Dataset / Sync ──────────────────────────────────────────────


class DatasetManifestResponse(BaseModel):
    """Current dataset version info for kiosk sync checks (FR-07)."""

    version: str
    checksum: str
    created_at: datetime
    notes: str | None = None


class SyncManifestResponse(BaseModel):
    """Private kiosk sync manifest."""

    version: str
    checksum: str
    created_at: datetime
    notes: str | None = None
    package_url: str
    package_size: int
    package_checksum: str


# ── Admin Operations ────────────────────────────────────────────


class ImportRequest(BaseModel):
    """Request body for import trigger."""

    source_path: str = Field(
        ..., description="Path to MapBundle or hustmap snapshot directory"
    )
    adapter: str = Field(
        default="hustmap",
        description="Source adapter: 'custom' or 'hustmap'",
    )
    dry_run: bool = Field(
        default=False,
        description="If true, validate only without committing",
    )


class ImportResponse(BaseModel):
    """Result of import operation."""

    status: str = Field(..., description="activated | dry_run | error")
    counts: dict[str, int] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class GraphGenerateRequest(BaseModel):
    """Request body for graph generation trigger."""

    tile_dir: str = Field(
        default="data/hustmap/raw/latest/tiles",
        description="Directory containing source tiles",
    )
    zoom: int = Field(default=16, description="Tile zoom level")
    kiosk_lat: float = Field(default=21.0036, description="Kiosk origin lat")
    kiosk_lon: float = Field(default=105.8431, description="Kiosk origin lon")
    snap_radius: float = Field(default=5.0, description="Node merge radius (m)")


class GraphGenerateResponse(BaseModel):
    """Result of graph generation."""

    status: str
    total_nodes: int = 0
    total_edges: int = 0
    details: dict = Field(default_factory=dict)


class GraphValidateResponse(BaseModel):
    """Result of graph validation."""

    status: str
    errors: int = 0
    warnings: int = 0
    nodes: int = 0
    edges: int = 0
    checks: dict = Field(default_factory=dict)


class DatasetBuildRequest(BaseModel):
    """Request body for dataset build trigger."""

    version: str | None = Field(
        default=None,
        description="Version tag (auto-generated if omitted)",
    )
    source_provider: str | None = Field(
        default=None, description="Source provider name"
    )
    source_version: str | None = Field(
        default=None, description="Source version identifier"
    )


class DatasetBuildResponse(BaseModel):
    """Result of dataset build."""

    status: str
    version: str
    output_dir: str
    counts: dict[str, int] = Field(default_factory=dict)


class DatasetPublishRequest(BaseModel):
    """Request body for dataset publish."""

    version: str = Field(
        ..., description="Version tag to publish (must exist in data/datasets/)"
    )


class DatasetPublishResponse(BaseModel):
    """Result of dataset publish."""

    status: str
    version: str
    message: str = ""


class DatasetVersionResponse(BaseModel):
    """Dataset version info from DB."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    version: str
    checksum: str
    created_at: datetime
    notes: str | None = None


class DatasetStatusResponse(BaseModel):
    """Current dataset status overview."""

    current_version: str | None = None
    current_checksum: str | None = None
    last_known_good: str | None = None
    versions: list[DatasetVersionResponse] = Field(default_factory=list)


# ── Settings ────────────────────────────────────────────────────


class SettingResponse(BaseModel):
    """A single key-value setting."""

    model_config = ConfigDict(from_attributes=True)

    key: str
    value: str
    description: str | None = None


class SettingUpdateRequest(BaseModel):
    """Request to set one or more settings."""

    settings: dict[str, str] = Field(
        ..., description="Map of setting keys to new values"
    )
