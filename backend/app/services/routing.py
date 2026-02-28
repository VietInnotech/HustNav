"""Routing service — Dijkstra shortest-path on the navigation graph.

Implements FR-03 (Route Generation) from PRD.md.
Supports weighted-graph Dijkstra with bidirectional edges.
Segments the route into outdoor/indoor chunks for map rendering (FR-04).

Reference: AGENTS.md §Routing and Graph Data
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.edge import Edge
from backend.app.models.floor import Floor
from backend.app.models.node import GraphType, Node


@dataclass
class PathResult:
    """Raw shortest-path output."""

    distance: float
    node_ids: list[int]


@dataclass
class SegmentInfo:
    """A contiguous route segment (outdoor or one indoor floor)."""

    segment_type: str  # "outdoor" | "indoor"
    building_id: int | None
    floor_id: int | None
    floor_level: int | None
    node_ids: list[int]
    distance: float


@dataclass
class RouteResult:
    """Full route with segmented breakdown."""

    start_node_id: int
    end_node_id: int
    total_distance: float
    segments: list[SegmentInfo]
    nodes: dict[int, Node] = field(repr=False)


def _build_adjacency(session: Session) -> dict[int, list[tuple[int, float]]]:
    """Load all edges into an adjacency list."""
    adj: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for edge in session.execute(select(Edge)).scalars().all():
        adj[edge.from_node_id].append((edge.to_node_id, edge.weight))
        if edge.bidirectional:
            adj[edge.to_node_id].append((edge.from_node_id, edge.weight))
    return adj


def dijkstra(session: Session, start_id: int, end_id: int) -> PathResult | None:
    """Run Dijkstra on the graph.

    Returns PathResult with (distance, ordered node IDs) or None if unreachable.
    """
    adj = _build_adjacency(session)

    dist: dict[int, float] = {start_id: 0.0}
    prev: dict[int, int | None] = {start_id: None}
    pq: list[tuple[float, int]] = [(0.0, start_id)]

    while pq:
        d, u = heapq.heappop(pq)
        if u == end_id:
            break
        if d > dist.get(u, float("inf")):
            continue
        for v, w in adj[u]:
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))

    if end_id not in dist:
        return None

    path: list[int] = []
    cur: int | None = end_id
    while cur is not None:
        path.append(cur)
        cur = prev.get(cur)
    path.reverse()

    return PathResult(distance=dist[end_id], node_ids=path)


def _load_nodes(session: Session, node_ids: list[int]) -> dict[int, Node]:
    """Bulk-load nodes by IDs."""
    if not node_ids:
        return {}
    nodes = session.execute(
        select(Node).where(Node.id.in_(node_ids))
    ).scalars().all()
    return {n.id: n for n in nodes}


def _load_floor_levels(session: Session, floor_ids: set[int]) -> dict[int, int]:
    """Map floor_id → level for segment annotation."""
    if not floor_ids:
        return {}
    floors = session.execute(
        select(Floor).where(Floor.id.in_(floor_ids))
    ).scalars().all()
    return {f.id: f.level for f in floors}


def _is_outdoor(node: Node) -> bool:
    """True if the node logically belongs to the outdoor network."""
    return node.graph_type in (
        GraphType.OUTDOOR,
        GraphType.KIOSK,
        GraphType.PARKING,
        GraphType.ENTRANCE,
    )


def _segment_route(
    path_ids: list[int],
    nodes: dict[int, Node],
    adj_weights: dict[tuple[int, int], float],
    floor_levels: dict[int, int],
) -> list[SegmentInfo]:
    """Split a node path into contiguous outdoor/indoor segments.

    Transition edges (between segments) are included in the new segment
    by duplicating the boundary node as the first node of the next segment.
    This ensures segment distances sum exactly to the total route distance.
    """
    if not path_ids:
        return []

    segments: list[SegmentInfo] = []
    current_ids: list[int] = [path_ids[0]]
    first = nodes[path_ids[0]]
    current_type = "outdoor" if _is_outdoor(first) else "indoor"
    current_building = first.building_id
    current_floor = first.floor_id

    for i in range(1, len(path_ids)):
        nid = path_ids[i]
        node = nodes[nid]
        node_seg_type = "outdoor" if _is_outdoor(node) else "indoor"

        # Start new segment on type change or floor/building change for indoor
        new_segment = False
        if node_seg_type != current_type:
            new_segment = True
        elif node_seg_type == "indoor" and (
            node.building_id != current_building or node.floor_id != current_floor
        ):
            new_segment = True

        if new_segment:
            # Flush current segment (without the transition edge)
            seg_dist = 0.0
            for j in range(len(current_ids) - 1):
                seg_dist += adj_weights.get(
                    (current_ids[j], current_ids[j + 1]), 0.0
                )
            segments.append(
                SegmentInfo(
                    segment_type=current_type,
                    building_id=current_building if current_type == "indoor" else None,
                    floor_id=current_floor if current_type == "indoor" else None,
                    floor_level=floor_levels.get(current_floor) if current_floor else None,
                    node_ids=list(current_ids),
                    distance=seg_dist,
                )
            )
            # New segment starts with boundary node from previous segment
            # so the transition edge is included in the new segment's distance.
            boundary = current_ids[-1]
            current_ids = [boundary, nid]
            current_type = node_seg_type
            current_building = node.building_id
            current_floor = node.floor_id
        else:
            current_ids.append(nid)

    # Flush last segment
    seg_dist = 0.0
    for j in range(len(current_ids) - 1):
        seg_dist += adj_weights.get((current_ids[j], current_ids[j + 1]), 0.0)
    segments.append(
        SegmentInfo(
            segment_type=current_type,
            building_id=current_building if current_type == "indoor" else None,
            floor_id=current_floor if current_type == "indoor" else None,
            floor_level=floor_levels.get(current_floor) if current_floor else None,
            node_ids=list(current_ids),
            distance=seg_dist,
        )
    )

    return segments


def _build_adj_weights(session: Session) -> dict[tuple[int, int], float]:
    """Build (from, to) → weight lookup including bidirectional."""
    weights: dict[tuple[int, int], float] = {}
    for e in session.execute(select(Edge)).scalars().all():
        weights[(e.from_node_id, e.to_node_id)] = e.weight
        if e.bidirectional:
            weights[(e.to_node_id, e.from_node_id)] = e.weight
    return weights


def compute_route(session: Session, start_id: int, end_id: int) -> RouteResult | None:
    """Full route computation with segmentation.

    Returns RouteResult or None if no path exists.
    """
    path = dijkstra(session, start_id, end_id)
    if path is None:
        return None

    nodes = _load_nodes(session, path.node_ids)

    # Verify start and end nodes exist
    if start_id not in nodes or end_id not in nodes:
        return None

    floor_ids = {n.floor_id for n in nodes.values() if n.floor_id is not None}
    floor_levels = _load_floor_levels(session, floor_ids)

    adj_weights = _build_adj_weights(session)

    segments = _segment_route(path.node_ids, nodes, adj_weights, floor_levels)

    return RouteResult(
        start_node_id=start_id,
        end_node_id=end_id,
        total_distance=path.distance,
        segments=segments,
        nodes=nodes,
    )
