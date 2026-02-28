"""Tests for basic shortest-path routing on the graph.

Uses Dijkstra on the small_campus fixture to verify route
correctness between kiosk → room → room scenarios.
"""

from __future__ import annotations

import heapq
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Edge, Node
from backend.app.models.node import GraphType


def _dijkstra(
    session: Session, start_id: int, end_id: int
) -> tuple[float | None, list[int]]:
    """Run Dijkstra on the graph. Returns (distance, path) or (None, [])."""
    adj: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for e in session.execute(select(Edge)).scalars().all():
        adj[e.from_node_id].append((e.to_node_id, e.weight))
        if e.bidirectional:
            adj[e.to_node_id].append((e.from_node_id, e.weight))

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
        return None, []

    path: list[int] = []
    cur: int | None = end_id
    while cur is not None:
        path.append(cur)
        cur = prev.get(cur)
    path.reverse()
    return dist[end_id], path


class TestKioskToRoom:
    def test_kiosk_to_room_101(self, session: Session, small_campus: dict):
        kiosk = small_campus["kiosk"]
        rn1 = small_campus["room_nodes"][0]  # Room 101
        cost, path = _dijkstra(session, kiosk.id, rn1.id)
        assert cost is not None, "No route from kiosk to Room 101"
        assert cost > 0
        assert path[0] == kiosk.id
        assert path[-1] == rn1.id
        # Path should include kiosk → outdoor → entrance → hallway → room
        assert len(path) >= 4

    def test_kiosk_to_room_in_other_building(self, session: Session, small_campus: dict):
        kiosk = small_campus["kiosk"]
        rn4 = small_campus["room_nodes"][3]  # Room D301
        cost, path = _dijkstra(session, kiosk.id, rn4.id)
        assert cost is not None, "No route from kiosk to Room D301"
        assert path[0] == kiosk.id
        assert path[-1] == rn4.id

    def test_kiosk_to_second_floor(self, session: Session, small_campus: dict):
        kiosk = small_campus["kiosk"]
        rn3 = small_campus["room_nodes"][2]  # Room 201 (floor 2)
        cost, path = _dijkstra(session, kiosk.id, rn3.id)
        assert cost is not None, "No route from kiosk to Room 201 (2F)"
        # Should go through vertical transit
        node_types = []
        all_nodes = {n.id: n for n in session.execute(select(Node)).scalars().all()}
        for nid in path:
            node_types.append(all_nodes[nid].graph_type)
        assert GraphType.VERTICAL_TRANSIT in node_types, (
            "Route to 2F should use vertical transit"
        )


class TestRoomToRoom:
    def test_same_floor(self, session: Session, small_campus: dict):
        rn1 = small_campus["room_nodes"][0]  # Room 101
        rn2 = small_campus["room_nodes"][1]  # Room 102
        cost, path = _dijkstra(session, rn1.id, rn2.id)
        assert cost is not None, "No route between rooms on same floor"
        # Should go room → hallway → room (3 hops)
        assert len(path) == 3

    def test_cross_floor(self, session: Session, small_campus: dict):
        rn1 = small_campus["room_nodes"][0]  # Room 101 (1F)
        rn3 = small_campus["room_nodes"][2]  # Room 201 (2F)
        cost, path = _dijkstra(session, rn1.id, rn3.id)
        assert cost is not None, "No route between floors"
        assert len(path) > 3  # room → hallway → VT → hallway → room

    def test_cross_building(self, session: Session, small_campus: dict):
        rn1 = small_campus["room_nodes"][0]  # Room 101 in C1
        rn4 = small_campus["room_nodes"][3]  # Room D301 in D3
        cost, path = _dijkstra(session, rn1.id, rn4.id)
        assert cost is not None, "No route between buildings"
        # Must traverse outdoor network
        all_nodes = {n.id: n for n in session.execute(select(Node)).scalars().all()}
        outdoor_in_path = [
            nid for nid in path if all_nodes[nid].graph_type == GraphType.OUTDOOR
        ]
        assert len(outdoor_in_path) > 0, "Cross-building route should use outdoor network"


class TestNoRoute:
    def test_isolated_node_unreachable(self, session: Session, small_campus: dict):
        isolated = Node(graph_type=GraphType.OUTDOOR, label="nowhere", x=0, y=0)
        session.add(isolated)
        session.flush()
        kiosk = small_campus["kiosk"]
        cost, path = _dijkstra(session, kiosk.id, isolated.id)
        assert cost is None
        assert path == []


class TestRouteCost:
    def test_cost_monotonic(self, session: Session, small_campus: dict):
        """Route cost should monotonically increase along the path."""
        kiosk = small_campus["kiosk"]
        rn4 = small_campus["room_nodes"][3]
        cost, path = _dijkstra(session, kiosk.id, rn4.id)
        assert cost is not None

        # Verify partial costs are monotonically increasing
        adj: dict[int, list[tuple[int, float]]] = defaultdict(list)
        for e in session.execute(select(Edge)).scalars().all():
            adj[e.from_node_id].append((e.to_node_id, e.weight))
            if e.bidirectional:
                adj[e.to_node_id].append((e.from_node_id, e.weight))

        cumulative = 0.0
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            w = next(w for nid, w in adj[u] if nid == v)
            cumulative += w
            assert cumulative > 0

        assert abs(cumulative - cost) < 1e-6
