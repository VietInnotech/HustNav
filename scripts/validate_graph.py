"""Validate the HustNav navigation graph for structural correctness.

Checks performed:
  1. Connectivity  – single connected component (or report isolated clusters).
  2. Orphan nodes  – nodes not referenced by any edge.
  3. Room coverage  – every Room row has a linked node_id.
  4. Facility coverage – every Facility row has a linked node_id.
  5. Entrance bridging – every entrance node has ≥1 edge to an OUTDOOR node.
  6. Floor coverage – every Floor has ≥1 hallway node.
  7. Weight sanity – no zero or negative edge weights.
  8. Kiosk reachability – BFS from kiosk can reach all entrance nodes.

Usage:
    PYTHONPATH=. python scripts/validate_graph.py [--fail-on-warn]
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections import defaultdict, deque

from sqlalchemy import select, func

from backend.app.db import SessionLocal
from backend.app.models import Building, Edge, Facility, Floor, Node, Room
from backend.app.models.node import GraphType

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)


def _build_adjacency(session) -> dict[int, set[int]]:
    """Build undirected adjacency list from all edges."""
    adj: dict[int, set[int]] = defaultdict(set)
    edges = session.execute(select(Edge)).scalars().all()
    for e in edges:
        adj[e.from_node_id].add(e.to_node_id)
        if e.bidirectional:
            adj[e.to_node_id].add(e.from_node_id)
    return adj


def _bfs_component(adj: dict[int, set[int]], start: int) -> set[int]:
    """BFS from start, return set of reachable node ids."""
    visited: set[int] = set()
    queue: deque[int] = deque([start])
    visited.add(start)
    while queue:
        curr = queue.popleft()
        for neighbor in adj.get(curr, set()):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    return visited


def run_validation(*, fail_on_warn: bool = False) -> dict:
    """Run all graph validation checks. Returns summary dict."""
    session = SessionLocal()
    errors: list[str] = []
    warnings: list[str] = []
    info: list[str] = []

    try:
        all_nodes = session.execute(select(Node)).scalars().all()
        node_by_id = {n.id: n for n in all_nodes}
        all_edges = session.execute(select(Edge)).scalars().all()

        if not all_nodes:
            errors.append("No graph nodes found in database.")
            _report(errors, warnings, info)
            return {"errors": len(errors), "warnings": len(warnings)}

        info.append(f"Graph has {len(all_nodes)} nodes and {len(all_edges)} edges.")

        # ── 1. Connectivity ──────────────────────────────────────
        adj = _build_adjacency(session)
        all_node_ids = set(node_by_id.keys())
        visited: set[int] = set()
        components: list[set[int]] = []

        for nid in all_node_ids:
            if nid not in visited:
                comp = _bfs_component(adj, nid)
                components.append(comp)
                visited |= comp

        if len(components) == 1:
            info.append("Graph is fully connected (1 component).")
        else:
            # Sort by size descending
            components.sort(key=len, reverse=True)
            main_size = len(components[0])
            msg = (
                f"Graph has {len(components)} connected components. "
                f"Main component: {main_size} nodes. "
                f"Isolated clusters: {[len(c) for c in components[1:]]}"
            )
            warnings.append(msg)

            # Show sample nodes from smaller clusters
            for i, comp in enumerate(components[1:6], 2):
                sample = list(comp)[:3]
                labels = [node_by_id[nid].label for nid in sample if nid in node_by_id]
                warnings.append(f"  Component {i} ({len(comp)} nodes): {labels}")

        # ── 2. Orphan nodes ──────────────────────────────────────
        nodes_in_edges = set()
        for e in all_edges:
            nodes_in_edges.add(e.from_node_id)
            nodes_in_edges.add(e.to_node_id)

        orphans = all_node_ids - nodes_in_edges
        if orphans:
            orphan_labels = [
                f"{node_by_id[nid].label} ({node_by_id[nid].graph_type.value})"
                for nid in list(orphans)[:10]
            ]
            warnings.append(
                f"{len(orphans)} orphan node(s) with no edges: {orphan_labels}"
            )
        else:
            info.append("No orphan nodes.")

        # ── 3. Room coverage ─────────────────────────────────────
        rooms_without_node = (
            session.execute(
                select(func.count()).select_from(Room).where(Room.node_id.is_(None))
            )
            .scalar_one()
        )
        total_rooms = session.execute(
            select(func.count()).select_from(Room)
        ).scalar_one()

        if rooms_without_node > 0:
            warnings.append(
                f"{rooms_without_node}/{total_rooms} rooms have no linked graph node."
            )
        else:
            info.append(f"All {total_rooms} rooms have linked graph nodes.")

        # ── 4. Facility coverage ─────────────────────────────────
        fac_without_node = (
            session.execute(
                select(func.count())
                .select_from(Facility)
                .where(Facility.node_id.is_(None))
            )
            .scalar_one()
        )
        total_fac = session.execute(
            select(func.count()).select_from(Facility)
        ).scalar_one()

        if total_fac > 0 and fac_without_node > 0:
            warnings.append(
                f"{fac_without_node}/{total_fac} facilities have no linked graph node."
            )
        elif total_fac > 0:
            info.append(f"All {total_fac} facilities have linked graph nodes.")

        # ── 5. Entrance bridging ─────────────────────────────────
        entrance_nodes = [n for n in all_nodes if n.graph_type == GraphType.ENTRANCE]
        unbridged = 0
        for en in entrance_nodes:
            neighbors = adj.get(en.id, set())
            has_outdoor = any(
                node_by_id[nid].graph_type == GraphType.OUTDOOR
                for nid in neighbors
                if nid in node_by_id
            )
            if not has_outdoor:
                unbridged += 1

        if unbridged > 0:
            warnings.append(
                f"{unbridged}/{len(entrance_nodes)} entrance nodes lack a "
                f"direct edge to an OUTDOOR path node."
            )
        else:
            info.append(
                f"All {len(entrance_nodes)} entrances are bridged to outdoor network."
            )

        # ── 6. Floor coverage ────────────────────────────────────
        all_floors = session.execute(select(Floor)).scalars().all()
        hallway_floor_ids = {
            n.floor_id
            for n in all_nodes
            if n.graph_type == GraphType.HALLWAY and n.floor_id is not None
        }
        floors_without_hallway = [
            f for f in all_floors if f.id not in hallway_floor_ids
        ]
        if floors_without_hallway:
            warnings.append(
                f"{len(floors_without_hallway)}/{len(all_floors)} floors "
                f"have no hallway node."
            )
        else:
            info.append(f"All {len(all_floors)} floors have hallway nodes.")

        # ── 7. Weight sanity ─────────────────────────────────────
        bad_weights = [
            e for e in all_edges if e.weight is None or e.weight <= 0
        ]
        if bad_weights:
            errors.append(
                f"{len(bad_weights)} edges have zero/negative/null weights."
            )
        else:
            info.append("All edge weights are positive.")

        # ── 8. Kiosk reachability ────────────────────────────────
        kiosk_nodes = [n for n in all_nodes if n.graph_type == GraphType.KIOSK]
        if kiosk_nodes:
            kiosk = kiosk_nodes[0]
            reachable = _bfs_component(adj, kiosk.id)
            reachable_entrances = sum(
                1 for en in entrance_nodes if en.id in reachable
            )
            if reachable_entrances < len(entrance_nodes):
                unreachable = len(entrance_nodes) - reachable_entrances
                warnings.append(
                    f"Kiosk cannot reach {unreachable}/{len(entrance_nodes)} "
                    f"entrance nodes."
                )
            else:
                info.append(
                    f"Kiosk can reach all {len(entrance_nodes)} entrance nodes."
                )
        else:
            warnings.append("No kiosk node found in graph.")

    finally:
        session.close()

    _report(errors, warnings, info)

    result = {
        "errors": len(errors),
        "warnings": len(warnings),
        "nodes": len(all_nodes),
        "edges": len(all_edges),
    }

    if errors or (fail_on_warn and warnings):
        return result  # caller decides exit code

    return result


def _report(
    errors: list[str], warnings: list[str], info: list[str]
) -> None:
    for msg in info:
        log.info("  ✓ %s", msg)
    for msg in warnings:
        log.warning("  ⚠ %s", msg)
    for msg in errors:
        log.error("  ✗ %s", msg)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate HustNav nav graph")
    parser.add_argument(
        "--fail-on-warn",
        action="store_true",
        help="Exit with code 1 if any warnings are present.",
    )
    args = parser.parse_args()

    log.info("=== Graph Validation ===")
    result = run_validation(fail_on_warn=args.fail_on_warn)

    if result["errors"] > 0:
        log.error("FAIL: %d error(s).", result["errors"])
        sys.exit(1)
    if args.fail_on_warn and result["warnings"] > 0:
        log.error("FAIL: %d warning(s) with --fail-on-warn.", result["warnings"])
        sys.exit(1)

    log.info("PASS: %d nodes, %d edges validated.", result["nodes"], result["edges"])


if __name__ == "__main__":
    main()
