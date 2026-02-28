"""Generate the HustNav navigation graph from vector tiles + DB entities.

Architecture:
  Layer 1 (Outdoor path network): Extracted from .pbf vector tiles.
          Tiles contain actual road/footway/path geometry.
          Each coordinate point becomes a graph node; consecutive segment
          points become edges weighted by haversine distance.

  Layer 2 (Entity bridging): Building entrance, parking, and kiosk nodes are
          snapped to the nearest outdoor path node to connect them to the
          walkable network.

  Layer 3 (Indoor star topology): Per building – entrance → vertical transit →
          floor hallways → room nodes.

Customization:
  - --tile-dir      Point to a different tile snapshot directory.
  - --zoom          Use a different zoom level (16 recommended).
  - --snap-radius   Max meters for snapping entities to path nodes.
  - --config        JSON config file overriding defaults.
  - Highway weight multipliers in HIGHWAY_WEIGHT_FACTOR dict.

Works with both hustmap-adapter and custom-adapter imports — reads
entities from the database regardless of which adapter populated them.

Usage:
    PYTHONPATH=. python scripts/generate_nav_graph.py [OPTIONS]
"""

from __future__ import annotations

import argparse
import glob
import logging
import math
import os
import sys
from collections import defaultdict, deque

import mapbox_vector_tile
from sqlalchemy import select, update

from backend.app.db import SessionLocal
from backend.app.models import Building, Edge, Facility, Floor, Node, Room
from backend.app.models.node import GraphType

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

# ── Defaults ──────────────────────────────────────────────────────────
DEFAULT_TILE_DIR = "data/hustmap/raw/latest/map/tiles/map26maptiler"
DEFAULT_ZOOM = 16
DEFAULT_KIOSK_LAT = 21.0048
DEFAULT_KIOSK_LON = 105.8450

# Max metres to snap a building/parking to the nearest outdoor path node.
DEFAULT_SNAP_RADIUS = 100.0

# Highway types to include in the walkable outdoor graph.
# Values are weight multipliers (1.0 = normal walk, higher = less preferred).
HIGHWAY_WEIGHT_FACTOR: dict[str, float] = {
    "footway": 1.0,
    "path": 1.0,
    "steps": 1.8,  # stairs are slower
    "service": 1.0,  # campus service roads are walkable
    "residential": 1.0,
    "cycleway": 1.2,  # can walk, slightly less ideal
    "secondary": 1.3,  # larger road, less pleasant
    "secondary_link": 1.3,
    "primary": 1.5,  # busy road
    "primary_link": 1.5,
}
# Highway types NOT in this dict (e.g. "none") are included with factor 1.0.
# Set a type to 0 to exclude it entirely.

# Indoor topology weights (metres)
ENTRANCE_TO_HALLWAY_WEIGHT = 5.0
FLOOR_TRANSITION_WEIGHT = 15.0  # per floor level difference
HALLWAY_TO_ROOM_WEIGHT = 20.0

# Small offset for synthesized indoor coordinates (degrees)
FLOOR_LAT_OFFSET = 0.00002  # ~2 m per floor
ROOM_LON_OFFSET = 0.000005  # ~0.5 m per room

# Coordinate precision for node deduplication (7 decimals ≈ 1 cm)
COORD_PRECISION = 7


# ── Geometry helpers ──────────────────────────────────────────────────


def tile_to_lonlat(
    z: int, x: int, y: int, px: float, py: float, extent: int = 4096
) -> tuple[float, float]:
    """Convert tile-local pixel (px, py) to WGS-84 (lon, lat)."""
    n = 2**z
    lon_left = x / n * 360.0 - 180.0
    lon_right = (x + 1) / n * 360.0 - 180.0
    lat_top = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    lat_bot = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    lon = lon_left + (px / extent) * (lon_right - lon_left)
    lat = lat_top + (py / extent) * (lat_bot - lat_top)
    return round(lon, COORD_PRECISION), round(lat, COORD_PRECISION)


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance in metres between two WGS-84 points."""
    R = 6_371_000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    )
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ── Tile extraction ──────────────────────────────────────────────────


def extract_outdoor_network(
    tile_dir: str,
    zoom: int,
) -> tuple[
    dict[tuple[float, float], None],
    list[tuple[tuple[float, float], tuple[float, float], float, str]],
]:
    """Parse vector tiles and return (node_coords_set, edges_list).

    Returns:
        nodes: dict keyed by (lon, lat) for dedup (values unused).
        edges: list of ((lon1,lat1), (lon2,lat2), weight_metres, highway_type).
    """
    tile_pattern = os.path.join(tile_dir, str(zoom), "*", "*.pbf")
    tile_paths = sorted(glob.glob(tile_pattern))
    if not tile_paths:
        log.warning("No tiles found at %s", tile_pattern)
        return {}, []

    nodes: dict[tuple[float, float], None] = {}
    # Edges keyed by sorted pair of coords to deduplicate across tile boundaries.
    edge_map: dict[
        tuple[tuple[float, float], tuple[float, float]], tuple[float, str]
    ] = {}

    tiles_parsed = 0
    features_parsed = 0

    for tile_path in tile_paths:
        if os.path.getsize(tile_path) < 50:
            continue

        parts = tile_path.split("/")
        x_str, y_pbf = parts[-2], parts[-1]
        x = int(x_str)
        y = int(y_pbf.replace(".pbf", ""))

        with open(tile_path, "rb") as f:
            decoded = mapbox_vector_tile.decode(f.read())

        if "lines" not in decoded:
            continue

        tiles_parsed += 1

        for feat in decoded["lines"]["features"]:
            hw = feat["properties"].get("highway", "none")

            # Check if this highway type should be excluded
            factor = HIGHWAY_WEIGHT_FACTOR.get(hw, 1.0)
            if factor == 0:
                continue

            geom = feat["geometry"]
            if geom["type"] == "LineString":
                coord_rings = [geom["coordinates"]]
            elif geom["type"] == "MultiLineString":
                coord_rings = geom["coordinates"]
            else:
                continue

            for ring in coord_rings:
                wgs_coords = [tile_to_lonlat(zoom, x, y, px, py) for px, py in ring]

                # Register nodes
                for c in wgs_coords:
                    nodes[c] = None

                # Register edges between consecutive points
                for i in range(len(wgs_coords) - 1):
                    c1 = wgs_coords[i]
                    c2 = wgs_coords[i + 1]
                    if c1 == c2:
                        continue

                    # Canonical key for dedup (always smaller coord first)
                    key = (min(c1, c2), max(c1, c2))
                    dist = haversine(c1[1], c1[0], c2[1], c2[0])
                    weighted_dist = dist * factor

                    # Keep shortest weight if duplicate
                    if key not in edge_map or weighted_dist < edge_map[key][0]:
                        edge_map[key] = (weighted_dist, hw)

                features_parsed += 1

    log.info(
        "Tile extraction (raw): %d tiles, %d features → %d nodes, %d edges.",
        tiles_parsed,
        features_parsed,
        len(nodes),
        len(edge_map),
    )

    # ── Tile-boundary merge ────────────────────────────────────
    # Vector tiles clip features at tile edges.  Two segments of the same
    # road end up with almost-identical (but not exact) endpoint coords.
    # Merge node pairs that are within MERGE_TOLERANCE_M of each other.
    MERGE_TOLERANCE_M = 5.0  # ~5 m — covers tile-clip gaps and near-intersections

    coord_list = list(nodes.keys())
    # Build a mapping: original coord → canonical coord
    canonical: dict[tuple[float, float], tuple[float, float]] = {
        c: c for c in coord_list
    }

    # Group coords into spatial buckets (~11 m grid at equator) for O(n) merge
    BUCKET_SIZE = 0.0001  # ~11 m in degrees
    buckets: dict[tuple[int, int], list[tuple[float, float]]] = defaultdict(list)
    for c in coord_list:
        bx = int(c[0] / BUCKET_SIZE)
        by = int(c[1] / BUCKET_SIZE)
        buckets[(bx, by)].append(c)

    merges = 0
    for (bx, by), bucket in buckets.items():
        # Also check adjacent buckets to catch boundary cases
        neighborhood = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                neighborhood.extend(buckets.get((bx + dx, by + dy), []))

        for c1 in bucket:
            if canonical[c1] != c1:
                continue  # already merged
            for c2 in neighborhood:
                if c2 <= c1 or canonical[c2] != c2:
                    continue
                d = haversine(c1[1], c1[0], c2[1], c2[0])
                if d < MERGE_TOLERANCE_M:
                    canonical[c2] = c1
                    merges += 1

    if merges:
        log.info("Merged %d node pair(s) across tile boundaries.", merges)

    # Rebuild nodes and edges with canonical coords
    merged_nodes: dict[tuple[float, float], None] = {}
    for c in coord_list:
        merged_nodes[canonical[c]] = None

    merged_edge_map: dict[
        tuple[tuple[float, float], tuple[float, float]], tuple[float, str]
    ] = {}
    for (c1, c2), (w, hw) in edge_map.items():
        cc1 = canonical.get(c1, c1)
        cc2 = canonical.get(c2, c2)
        if cc1 == cc2:
            continue  # collapsed to same node
        key = (min(cc1, cc2), max(cc1, cc2))
        if key not in merged_edge_map or w < merged_edge_map[key][0]:
            merged_edge_map[key] = (w, hw)

    edges = [(k[0], k[1], w, hw) for k, (w, hw) in merged_edge_map.items()]

    log.info(
        "After merge: %d unique nodes, %d unique edges.",
        len(merged_nodes),
        len(edges),
    )

    # ── Component bridging ─────────────────────────────────────
    # Even after node-merging, some road segments are visually connected
    # on the map but have no shared coordinate.  Bridge remaining gaps by
    # finding the closest pair of nodes between disconnected components
    # (up to BRIDGE_MAX_M) and adding a synthetic edge.
    BRIDGE_MAX_M = 50.0

    # Build lightweight adjacency from current edge list
    _adj: dict[tuple[float, float], set[tuple[float, float]]] = defaultdict(set)
    for c1, c2, _w, _hw in edges:
        _adj[c1].add(c2)
        _adj[c2].add(c1)

    # BFS to discover components
    _visited: set[tuple[float, float]] = set()
    _components: list[set[tuple[float, float]]] = []
    for coord in merged_nodes:
        if coord in _visited:
            continue
        comp: set[tuple[float, float]] = set()
        q = deque([coord])
        comp.add(coord)
        while q:
            cur = q.popleft()
            for nb in _adj.get(cur, set()):
                if nb not in comp:
                    comp.add(nb)
                    q.append(nb)
        _components.append(comp)
        _visited |= comp

    if len(_components) > 1:
        log.info(
            "Found %d outdoor components before bridging.",
            len(_components),
        )
        _components.sort(key=len, reverse=True)
        bridge_edges: list[
            tuple[tuple[float, float], tuple[float, float], float, str]
        ] = []

        # Iteratively bridge: merge each smaller component into the main
        main = _components[0]
        for comp in _components[1:]:
            best_dist = BRIDGE_MAX_M + 1
            best_pair: tuple[tuple[float, float], tuple[float, float]] | None = None
            for c1 in comp:
                for c2 in main:
                    d = haversine(c1[1], c1[0], c2[1], c2[0])
                    if d < best_dist:
                        best_dist = d
                        best_pair = (c1, c2)
            if best_pair is not None and best_dist <= BRIDGE_MAX_M:
                bridge_edges.append((best_pair[0], best_pair[1], best_dist, "bridge"))
                main |= comp  # absorb into main for future bridge searches

        edges.extend(bridge_edges)
        log.info(
            "Added %d bridge edges (max gap %.1f m). Remaining isolated: %d.",
            len(bridge_edges),
            max((e[2] for e in bridge_edges), default=0),
            len(_components) - 1 - len(bridge_edges),
        )

    return merged_nodes, edges


# ── Seed-based outdoor network (from imported pathways) ──────────────

GRAPH_SEED_PATH = "data/staging/graph_seed.json"


def extract_outdoor_from_seed(
    seed_path: str = GRAPH_SEED_PATH,
) -> tuple[
    dict[tuple[float, float], None],
    list[tuple[tuple[float, float], tuple[float, float], float, str]],
]:
    """Build outdoor network from a graph seed JSON file.

    The seed file is written by the import pipeline when a MapBundle
    provides explicit pathway geometry (custom source flow).

    Returns (node_coords, edges) in the same shape as extract_outdoor_network.
    """
    import json as _json

    with open(seed_path, encoding="utf-8") as f:
        seed = _json.load(f)

    nodes: dict[tuple[float, float], None] = {}
    edges: list[tuple[tuple[float, float], tuple[float, float], float, str]] = []

    for pw in seed.get("pathways", []):
        geom = pw.get("geometry", {})
        hw = pw.get("highway", "path")
        factor = pw.get("weight_factor") or HIGHWAY_WEIGHT_FACTOR.get(hw, 1.0)

        if geom.get("type") == "LineString":
            coord_rings = [geom.get("coordinates", [])]
        elif geom.get("type") == "MultiLineString":
            coord_rings = geom.get("coordinates", [])
        else:
            continue

        for ring in coord_rings:
            wgs_coords = [
                (round(c[0], COORD_PRECISION), round(c[1], COORD_PRECISION))
                for c in ring
                if len(c) >= 2
            ]
            for c in wgs_coords:
                nodes[c] = None
            for i in range(len(wgs_coords) - 1):
                c1 = wgs_coords[i]
                c2 = wgs_coords[i + 1]
                if c1 == c2:
                    continue
                dist = haversine(c1[1], c1[0], c2[1], c2[0])
                edges.append((c1, c2, dist * factor, hw))

    log.info(
        "Seed extraction: %d pathway nodes, %d edges.",
        len(nodes),
        len(edges),
    )
    return nodes, edges


def find_nearest_node(
    target_lon: float,
    target_lat: float,
    coord_to_db_id: dict[tuple[float, float], int],
    max_dist: float,
) -> int | None:
    """Find the DB node id of the outdoor path node closest to (lon, lat)."""
    best_id: int | None = None
    best_dist = max_dist + 1

    for (lon, lat), db_id in coord_to_db_id.items():
        d = haversine(target_lat, target_lon, lat, lon)
        if d < best_dist:
            best_dist = d
            best_id = db_id

    if best_dist <= max_dist:
        return best_id
    return None


# ── Main graph generation ─────────────────────────────────────────────


def run_graph_generation(
    *,
    tile_dir: str,
    zoom: int,
    kiosk_lat: float,
    kiosk_lon: float,
    snap_radius: float,
) -> dict:
    """Generate the full navigation graph. Returns summary stats."""
    session = SessionLocal()
    stats: dict[str, int] = {
        "outdoor_path_nodes": 0,
        "entrance_nodes": 0,
        "hallway_nodes": 0,
        "room_nodes": 0,
        "vertical_transit_nodes": 0,
        "parking_nodes": 0,
        "kiosk_nodes": 0,
        "outdoor_path_edges": 0,
        "snap_edges": 0,
        "indoor_edges": 0,
        "total_nodes": 0,
        "total_edges": 0,
        "snap_failures": 0,
    }

    try:
        # Check / clear existing graph
        existing_node = session.execute(select(Node.id).limit(1)).first()
        if existing_node:
            log.warning("Clearing existing graph data …")
            session.execute(update(Room).values(node_id=None))
            session.execute(update(Facility).values(node_id=None))
            session.query(Edge).delete()
            session.query(Node).delete()
            session.flush()
            log.info("Cleared.")

        # Load entities from DB
        buildings = (
            session.execute(select(Building).order_by(Building.id)).scalars().all()
        )

        floors_by_building: dict[int, list[Floor]] = {}
        for b in buildings:
            floors_by_building[b.id] = (
                session.execute(
                    select(Floor).where(Floor.building_id == b.id).order_by(Floor.level)
                )
                .scalars()
                .all()
            )

        rooms_by_floor: dict[int, list[Room]] = {}
        for r in session.execute(select(Room).order_by(Room.id)).scalars().all():
            rooms_by_floor.setdefault(r.floor_id, []).append(r)

        facilities = session.execute(select(Facility)).scalars().all()

        # ==============================================================
        # Layer 1: Extract outdoor path network from tiles or seed data
        # ==============================================================
        node_coords, raw_edges = extract_outdoor_network(tile_dir, zoom)
        used_seed_network = False

        # If tile extraction found nothing, fall back to imported seed data
        if not node_coords and os.path.isfile(GRAPH_SEED_PATH):
            log.info(
                "No tiles found — falling back to graph seed at %s",
                GRAPH_SEED_PATH,
            )
            node_coords, raw_edges = extract_outdoor_from_seed(GRAPH_SEED_PATH)
            used_seed_network = True

        if not node_coords:
            log.error(
                "No outdoor network data: neither tiles at %s nor seed at %s.",
                tile_dir,
                GRAPH_SEED_PATH,
            )
            sys.exit(1)

        # Bulk-insert outdoor path nodes
        coord_to_db_id: dict[tuple[float, float], int] = {}

        for lonlat in node_coords:
            n = Node(
                graph_type=GraphType.OUTDOOR,
                label="path",
                x=lonlat[0],  # lon
                y=lonlat[1],  # lat
            )
            session.add(n)
            session.flush()
            coord_to_db_id[lonlat] = n.id

        stats["outdoor_path_nodes"] = len(coord_to_db_id)
        log.info("Inserted %d outdoor path nodes.", stats["outdoor_path_nodes"])

        # Bulk-insert outdoor path edges
        for c1, c2, weight, _hw in raw_edges:
            session.add(
                Edge(
                    from_node_id=coord_to_db_id[c1],
                    to_node_id=coord_to_db_id[c2],
                    weight=round(weight, 2),
                    bidirectional=True,
                )
            )
        stats["outdoor_path_edges"] = len(raw_edges)
        session.flush()
        log.info("Inserted %d outdoor path edges.", stats["outdoor_path_edges"])

        # ==============================================================
        # Layer 2a: Entrance nodes + snap to path network
        # ==============================================================

        # Load explicit entrance overrides from seed when available.
        # Keyed by building_id → (lon, lat, label) from entrances.geojson.
        seed_entrance_overrides: dict[int, tuple[float, float, str | None]] = {}
        if used_seed_network and os.path.isfile(GRAPH_SEED_PATH):
            import json as _json

            with open(GRAPH_SEED_PATH, encoding="utf-8") as _f:
                _seed = _json.load(_f)
            for ent in _seed.get("entrances", []):
                bid = ent.get("building_id")
                lon = ent.get("coordinate_lon")
                lat = ent.get("coordinate_lat")
                if bid is not None and lon is not None and lat is not None:
                    seed_entrance_overrides[bid] = (lon, lat, ent.get("label"))
            if seed_entrance_overrides:
                log.info(
                    "Loaded %d explicit entrance overrides from seed.",
                    len(seed_entrance_overrides),
                )

        building_entrance_map: dict[int, Node] = {}

        for b in buildings:
            # Prefer seed entrance coords; fall back to building centroid.
            if b.id in seed_entrance_overrides:
                ent_lon, ent_lat, ent_label = seed_entrance_overrides[b.id]
            elif b.coordinate_lat is not None and b.coordinate_lon is not None:
                ent_lon = b.coordinate_lon
                ent_lat = b.coordinate_lat
                ent_label = None
            else:
                log.warning(
                    "Building %s (id=%d) has no coordinates, skipping.",
                    b.name,
                    b.id,
                )
                continue

            entrance = Node(
                graph_type=GraphType.ENTRANCE,
                label=ent_label or f"Entrance: {b.name}",
                x=ent_lon,
                y=ent_lat,
                building_id=b.id,
            )
            session.add(entrance)
            session.flush()
            building_entrance_map[b.id] = entrance
            stats["entrance_nodes"] += 1

            # Snap to nearest outdoor path node
            nearest_id = find_nearest_node(
                ent_lon,
                ent_lat,
                coord_to_db_id,
                snap_radius,
            )
            if nearest_id is not None:
                snap_node = session.get(Node, nearest_id)
                dist = haversine(
                    ent_lat,
                    ent_lon,
                    snap_node.y,
                    snap_node.x,
                )
                session.add(
                    Edge(
                        from_node_id=entrance.id,
                        to_node_id=nearest_id,
                        weight=round(dist, 2),
                        bidirectional=True,
                    )
                )
                stats["snap_edges"] += 1
            else:
                log.warning(
                    "No path node within %.0f m of building %s (%.6f, %.6f).",
                    snap_radius,
                    b.name,
                    ent_lat,
                    ent_lon,
                )
                stats["snap_failures"] += 1

        session.flush()

        # ==============================================================
        # Layer 2b: Parking / facility nodes + snap
        # ==============================================================
        facility_node_map: dict[int, Node] = {}

        for fac in facilities:
            if fac.coordinate_lat is None or fac.coordinate_lon is None:
                continue

            pnode = Node(
                graph_type=GraphType.PARKING,
                label=f"Parking: {fac.label_vi or fac.label_en or 'unknown'}",
                x=fac.coordinate_lon,
                y=fac.coordinate_lat,
            )
            session.add(pnode)
            session.flush()
            facility_node_map[fac.id] = pnode
            stats["parking_nodes"] += 1

            nearest_id = find_nearest_node(
                fac.coordinate_lon,
                fac.coordinate_lat,
                coord_to_db_id,
                snap_radius,
            )
            if nearest_id is not None:
                snap_node = session.get(Node, nearest_id)
                dist = haversine(
                    fac.coordinate_lat,
                    fac.coordinate_lon,
                    snap_node.y,
                    snap_node.x,
                )
                session.add(
                    Edge(
                        from_node_id=pnode.id,
                        to_node_id=nearest_id,
                        weight=round(dist, 2),
                        bidirectional=True,
                    )
                )
                stats["snap_edges"] += 1
            else:
                stats["snap_failures"] += 1

        session.flush()

        # ==============================================================
        # Layer 2c: Kiosk node + snap
        # ==============================================================
        kiosk_node = Node(
            graph_type=GraphType.KIOSK,
            label="Kiosk (main)",
            x=kiosk_lon,
            y=kiosk_lat,
        )
        session.add(kiosk_node)
        session.flush()
        stats["kiosk_nodes"] = 1

        nearest_id = find_nearest_node(
            kiosk_lon,
            kiosk_lat,
            coord_to_db_id,
            snap_radius,
        )
        if nearest_id is not None:
            snap_node = session.get(Node, nearest_id)
            dist = haversine(kiosk_lat, kiosk_lon, snap_node.y, snap_node.x)
            session.add(
                Edge(
                    from_node_id=kiosk_node.id,
                    to_node_id=nearest_id,
                    weight=round(dist, 2),
                    bidirectional=True,
                )
            )
            stats["snap_edges"] += 1
        else:
            stats["snap_failures"] += 1

        session.flush()

        # ==============================================================
        # Layer 3: Indoor star topology (unchanged)
        # ==============================================================
        for b in buildings:
            entrance = building_entrance_map.get(b.id)
            if entrance is None:
                continue

            floors = floors_by_building.get(b.id, [])
            if not floors:
                continue

            # Vertical transit node (stairwell / elevator)
            vt_node = Node(
                graph_type=GraphType.VERTICAL_TRANSIT,
                label=f"Stairs/Elevator: {b.name}",
                x=entrance.x + 0.00001,
                y=entrance.y + 0.00001,
                building_id=b.id,
            )
            session.add(vt_node)
            session.flush()
            stats["vertical_transit_nodes"] += 1

            # entrance ↔ vertical_transit
            session.add(
                Edge(
                    from_node_id=entrance.id,
                    to_node_id=vt_node.id,
                    weight=3.0,
                    bidirectional=True,
                )
            )
            stats["indoor_edges"] += 1

            floor_hallway_map: dict[int, Node] = {}

            for fl in floors:
                hallway = Node(
                    graph_type=GraphType.HALLWAY,
                    label=f"{b.name} Floor {fl.level} Hallway",
                    x=entrance.x,
                    y=entrance.y + FLOOR_LAT_OFFSET * fl.level,
                    floor_id=fl.id,
                    building_id=b.id,
                )
                session.add(hallway)
                session.flush()
                floor_hallway_map[fl.level] = hallway
                stats["hallway_nodes"] += 1

                # vertical_transit ↔ floor hallway
                floor_weight = (
                    FLOOR_TRANSITION_WEIGHT * abs(fl.level - 1)
                    + ENTRANCE_TO_HALLWAY_WEIGHT
                )
                session.add(
                    Edge(
                        from_node_id=vt_node.id,
                        to_node_id=hallway.id,
                        weight=round(floor_weight, 2),
                        bidirectional=True,
                    )
                )
                stats["indoor_edges"] += 1

                # Room nodes on this floor
                for idx, room in enumerate(rooms_by_floor.get(fl.id, [])):
                    room_node = Node(
                        graph_type=GraphType.ROOM,
                        label=(
                            f"Room: {room.room_code or room.name_en or room.name_vi or 'unknown'}"
                        ),
                        x=entrance.x + ROOM_LON_OFFSET * (idx + 1),
                        y=entrance.y + FLOOR_LAT_OFFSET * fl.level + ROOM_LON_OFFSET,
                        floor_id=fl.id,
                        building_id=b.id,
                    )
                    session.add(room_node)
                    session.flush()
                    stats["room_nodes"] += 1

                    # hallway ↔ room
                    session.add(
                        Edge(
                            from_node_id=hallway.id,
                            to_node_id=room_node.id,
                            weight=HALLWAY_TO_ROOM_WEIGHT,
                            bidirectional=True,
                        )
                    )
                    stats["indoor_edges"] += 1

                    room.node_id = room_node.id

            # entrance ↔ ground-floor hallway (shortcut that bypasses stairs)
            ground_hallway = floor_hallway_map.get(1)
            if ground_hallway:
                session.add(
                    Edge(
                        from_node_id=entrance.id,
                        to_node_id=ground_hallway.id,
                        weight=ENTRANCE_TO_HALLWAY_WEIGHT,
                        bidirectional=True,
                    )
                )
                stats["indoor_edges"] += 1

        # Update facility FK
        for fac_id, fnode in facility_node_map.items():
            fac = session.get(Facility, fac_id)
            if fac:
                fac.node_id = fnode.id

        session.flush()

        # Totals
        stats["total_nodes"] = (
            stats["outdoor_path_nodes"]
            + stats["entrance_nodes"]
            + stats["hallway_nodes"]
            + stats["room_nodes"]
            + stats["vertical_transit_nodes"]
            + stats["parking_nodes"]
            + stats["kiosk_nodes"]
        )
        stats["total_edges"] = (
            stats["outdoor_path_edges"] + stats["snap_edges"] + stats["indoor_edges"]
        )

        session.commit()
        log.info("Graph generation committed successfully.")

    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    log.info("=== Graph Generation Summary ===")
    for key, val in stats.items():
        log.info("  %-25s %d", key, val)

    return stats


# ── CLI ───────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate HustNav navigation graph from tiles + DB entities",
    )
    parser.add_argument(
        "--tile-dir",
        default=None,
        help="Path to the tile directory (default: %(default)s)",
    )
    parser.add_argument(
        "--zoom",
        type=int,
        default=None,
        help="Tile zoom level to use (default: 16)",
    )
    parser.add_argument("--kiosk-lat", type=float, default=None)
    parser.add_argument("--kiosk-lon", type=float, default=None)
    parser.add_argument(
        "--snap-radius",
        type=float,
        default=None,
        help="Max metres for snapping entities to path nodes (default: 100)",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="JSON config file overriding graph generation defaults.",
    )
    args = parser.parse_args()

    # Load config from file if specified
    cfg: dict = {}
    if args.config:
        import json as _json

        with open(args.config) as _f:
            cfg = _json.load(_f)
        log.info("Loaded graph config from %s", args.config)

    # CLI args override config, which overrides defaults
    tile_dir = args.tile_dir or cfg.get("tile_dir", DEFAULT_TILE_DIR)
    zoom = args.zoom if args.zoom is not None else cfg.get("zoom", DEFAULT_ZOOM)
    kiosk_lat = (
        args.kiosk_lat
        if args.kiosk_lat is not None
        else cfg.get("kiosk_lat", DEFAULT_KIOSK_LAT)
    )
    kiosk_lon = (
        args.kiosk_lon
        if args.kiosk_lon is not None
        else cfg.get("kiosk_lon", DEFAULT_KIOSK_LON)
    )
    snap_radius = (
        args.snap_radius
        if args.snap_radius is not None
        else cfg.get("snap_radius", DEFAULT_SNAP_RADIUS)
    )

    stats = run_graph_generation(
        tile_dir=tile_dir,
        zoom=zoom,
        kiosk_lat=kiosk_lat,
        kiosk_lon=kiosk_lon,
        snap_radius=snap_radius,
    )

    if stats["total_nodes"] == 0:
        log.error("No nodes generated!")
        sys.exit(1)

    if stats["snap_failures"] > 0:
        log.warning(
            "%d entities could not be snapped to the path network.",
            stats["snap_failures"],
        )

    log.info(
        "Done: %d nodes, %d edges (%d snap failures).",
        stats["total_nodes"],
        stats["total_edges"],
        stats["snap_failures"],
    )


if __name__ == "__main__":
    main()
