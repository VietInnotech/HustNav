"""Tests for graph validation logic.

Uses the small_campus fixture (SQLite in-memory) to verify the validator's
checks without needing a live PostgreSQL instance.
"""

from __future__ import annotations

from collections import defaultdict, deque

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Edge, Facility, Floor, Node, Room
from backend.app.models.node import GraphType


# ── Helper: replicate core validation logic for unit tests ────────

def _adj_from_session(session: Session) -> dict[int, set[int]]:
    adj: dict[int, set[int]] = defaultdict(set)
    for e in session.execute(select(Edge)).scalars().all():
        adj[e.from_node_id].add(e.to_node_id)
        if e.bidirectional:
            adj[e.to_node_id].add(e.from_node_id)
    return adj


def _bfs(adj: dict[int, set[int]], start: int) -> set[int]:
    visited: set[int] = set()
    queue: deque[int] = deque([start])
    visited.add(start)
    while queue:
        cur = queue.popleft()
        for nb in adj.get(cur, set()):
            if nb not in visited:
                visited.add(nb)
                queue.append(nb)
    return visited


class TestConnectivity:
    def test_small_campus_is_connected(self, session: Session, small_campus: dict):
        adj = _adj_from_session(session)
        kiosk = small_campus["kiosk"]
        reachable = _bfs(adj, kiosk.id)
        all_node_ids = {n.id for n in session.execute(select(Node)).scalars().all()}
        assert reachable == all_node_ids, (
            f"Unreachable nodes: {all_node_ids - reachable}"
        )

    def test_kiosk_reaches_all_entrances(self, session: Session, small_campus: dict):
        adj = _adj_from_session(session)
        kiosk = small_campus["kiosk"]
        reachable = _bfs(adj, kiosk.id)
        for en in small_campus["entrance_nodes"]:
            assert en.id in reachable, f"Entrance {en.label} not reachable from kiosk"

    def test_kiosk_reaches_all_rooms(self, session: Session, small_campus: dict):
        adj = _adj_from_session(session)
        kiosk = small_campus["kiosk"]
        reachable = _bfs(adj, kiosk.id)
        for rn in small_campus["room_nodes"]:
            assert rn.id in reachable, f"Room node {rn.label} not reachable"


class TestOrphanNodes:
    def test_no_orphans_in_small_campus(self, session: Session, small_campus: dict):
        nodes_in_edges: set[int] = set()
        for e in session.execute(select(Edge)).scalars().all():
            nodes_in_edges.add(e.from_node_id)
            nodes_in_edges.add(e.to_node_id)
        all_ids = {n.id for n in session.execute(select(Node)).scalars().all()}
        orphans = all_ids - nodes_in_edges
        assert len(orphans) == 0, f"Orphan node ids: {orphans}"


class TestCoverage:
    def test_all_rooms_have_nodes(self, session: Session, small_campus: dict):
        rooms = session.execute(select(Room)).scalars().all()
        for r in rooms:
            assert r.node_id is not None, f"Room {r.room_code} missing node_id"

    def test_all_floors_have_hallways(self, session: Session, small_campus: dict):
        hallway_floor_ids = {
            n.floor_id
            for n in session.execute(select(Node)).scalars().all()
            if n.graph_type == GraphType.HALLWAY and n.floor_id is not None
        }
        all_floors = session.execute(select(Floor)).scalars().all()
        for f in all_floors:
            assert f.id in hallway_floor_ids, f"Floor {f.id} (level={f.level}) has no hallway"

    def test_all_entrances_bridge_to_outdoor(self, session: Session, small_campus: dict):
        adj = _adj_from_session(session)
        all_nodes = {
            n.id: n for n in session.execute(select(Node)).scalars().all()
        }
        for en in small_campus["entrance_nodes"]:
            neighbors = adj.get(en.id, set())
            has_outdoor = any(
                all_nodes[nid].graph_type == GraphType.OUTDOOR
                for nid in neighbors if nid in all_nodes
            )
            assert has_outdoor, f"Entrance {en.label} has no outdoor edge"


class TestWeightSanity:
    def test_all_weights_positive(self, session: Session, small_campus: dict):
        for e in session.execute(select(Edge)).scalars().all():
            assert e.weight is not None and e.weight > 0, (
                f"Edge {e.id}: weight={e.weight}"
            )


class TestDisconnectedGraph:
    """Verify the validator can detect a deliberately broken graph."""

    def test_detects_isolated_node(self, session: Session, small_campus: dict):
        # Add an isolated node
        isolated = Node(graph_type=GraphType.OUTDOOR, label="isolated", x=0, y=0)
        session.add(isolated)
        session.flush()

        nodes_in_edges: set[int] = set()
        for e in session.execute(select(Edge)).scalars().all():
            nodes_in_edges.add(e.from_node_id)
            nodes_in_edges.add(e.to_node_id)
        all_ids = {n.id for n in session.execute(select(Node)).scalars().all()}
        orphans = all_ids - nodes_in_edges
        assert isolated.id in orphans

    def test_detects_disconnected_component(self, session: Session, small_campus: dict):
        # Add a disconnected pair
        n1 = Node(graph_type=GraphType.OUTDOOR, label="island1", x=0, y=0)
        n2 = Node(graph_type=GraphType.OUTDOOR, label="island2", x=0.01, y=0)
        session.add_all([n1, n2])
        session.flush()
        session.add(Edge(from_node_id=n1.id, to_node_id=n2.id, weight=100.0, bidirectional=True))
        session.flush()

        adj = _adj_from_session(session)
        kiosk = small_campus["kiosk"]
        reachable = _bfs(adj, kiosk.id)
        assert n1.id not in reachable
        assert n2.id not in reachable
