"""Unified bilingual search service.

Implements FR-01 (Unified Search) from PRD.md:
- Search by classroom code, department, office, and facility type.
- Partial matches with ranked results.
- Exact room code match ranks above partial/text similarity matches.
- No automatic translation fallback.

Works on PostgreSQL (pg_trgm for fuzzy) and SQLite (LIKE fallback for tests).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.models.building import Building
from backend.app.models.facility import Facility
from backend.app.models.floor import Floor
from backend.app.models.node import GraphType, Node
from backend.app.models.room import Room

# Maximum results returned per search
MAX_RESULTS = 20


@dataclass
class SearchHit:
    """A single search result."""

    entity_type: str  # "building" | "room" | "facility"
    entity_id: int
    building_id: int | None
    label: str
    label_secondary: str | None
    building_name: str | None
    floor_level: int | None
    node_id: int | None
    routable: bool
    routing_reason: str | None
    score: float


def _normalise(text: str) -> str:
    """Lowercase and strip for comparison."""
    return text.strip().lower()


def _score_match(query: str, value: str | None) -> float:
    """Simple relevance scorer.

    Scoring rules (matching FR-01 acceptance criteria):
    - Exact match: 100
    - Starts with query: 80
    - Contains query: 60
    - Otherwise: 0
    """
    if not value:
        return 0.0
    q = _normalise(query)
    v = _normalise(value)
    if v == q:
        return 100.0
    if v.startswith(q):
        return 80.0
    if q in v:
        return 60.0
    return 0.0


def _best_score(query: str, *fields: str | None) -> float:
    """Return highest score across multiple fields."""
    return max((_score_match(query, f) for f in fields), default=0.0)


def search(
    session: Session, query: str, *, limit: int = MAX_RESULTS
) -> list[SearchHit]:
    """Run bilingual search across buildings, rooms, and facilities.

    Returns results ranked by relevance score (descending).
    """
    if not query or not query.strip():
        return []

    q = query.strip()
    like_pattern = f"%{q}%"

    hits: list[SearchHit] = []

    # Map building -> entrance node for routable building destinations.
    building_entrance_nodes: dict[int, int] = {}
    entrance_rows = session.execute(
        select(Node.id, Node.building_id)
        .where(Node.graph_type == GraphType.ENTRANCE)
        .order_by(Node.id)
    ).all()
    for node_id, building_id in entrance_rows:
        if building_id is None:
            continue
        # Keep smallest node id as stable preferred entrance.
        if building_id not in building_entrance_nodes:
            building_entrance_nodes[building_id] = node_id

    # ── Search buildings ────────────────────────────────────────
    bldg_stmt = select(Building).where(
        or_(
            Building.name.ilike(like_pattern),
            Building.code.ilike(like_pattern),
            Building.display_name.ilike(like_pattern),
            Building.name_vi.ilike(like_pattern),
            Building.name_en.ilike(like_pattern),
        )
    )
    for b in session.execute(bldg_stmt).scalars().all():
        score = _best_score(q, b.name, b.code, b.display_name, b.name_vi, b.name_en)
        if score > 0:
            hits.append(
                SearchHit(
                    entity_type="building",
                    entity_id=b.id,
                    building_id=b.id,
                    label=b.display_name or b.name_vi or b.name,
                    label_secondary=b.name_en,
                    building_name=b.name,
                    floor_level=None,
                    node_id=building_entrance_nodes.get(b.id),
                    routable=b.id in building_entrance_nodes,
                    routing_reason=None
                    if b.id in building_entrance_nodes
                    else "Building has no entrance node",
                    score=score,
                )
            )

    # ── Search rooms ────────────────────────────────────────────
    room_stmt = (
        select(Room, Building.name.label("bname"), Floor.level.label("flevel"))
        .outerjoin(Building, Room.building_id == Building.id)
        .outerjoin(Floor, Room.floor_id == Floor.id)
        .where(
            or_(
                Room.room_code.ilike(like_pattern),
                Room.name_vi.ilike(like_pattern),
                Room.name_en.ilike(like_pattern),
                Room.display_name.ilike(like_pattern),
            )
        )
    )
    for row in session.execute(room_stmt).all():
        r = row[0]
        bname = row[1]
        flevel = row[2]
        score = _best_score(q, r.room_code, r.name_vi, r.name_en, r.display_name)
        if score > 0:
            hits.append(
                SearchHit(
                    entity_type="room",
                    entity_id=r.id,
                    building_id=r.building_id,
                    label=r.display_name or r.name_vi or r.room_code or f"Room {r.id}",
                    label_secondary=r.name_en,
                    building_name=bname,
                    floor_level=flevel,
                    node_id=r.node_id,
                    routable=r.node_id is not None,
                    routing_reason=None
                    if r.node_id is not None
                    else "Room is not linked to a graph node",
                    score=score,
                )
            )

    # ── Search facilities ───────────────────────────────────────
    fac_stmt = select(Facility).where(
        or_(
            Facility.type.ilike(like_pattern),
            Facility.label_vi.ilike(like_pattern),
            Facility.label_en.ilike(like_pattern),
            Facility.display_name.ilike(like_pattern),
        )
    )
    for f in session.execute(fac_stmt).scalars().all():
        score = _best_score(q, f.type, f.label_vi, f.label_en, f.display_name)
        if score > 0:
            hits.append(
                SearchHit(
                    entity_type="facility",
                    entity_id=f.id,
                    building_id=None,
                    label=f.display_name or f.label_vi or f.type,
                    label_secondary=f.label_en,
                    building_name=None,
                    floor_level=None,
                    node_id=f.node_id,
                    routable=f.node_id is not None,
                    routing_reason=None
                    if f.node_id is not None
                    else "Facility is not linked to a graph node",
                    score=score,
                )
            )

    # Sort by score descending, then by label for determinism
    hits.sort(key=lambda h: (-h.score, h.label))

    return hits[:limit]
