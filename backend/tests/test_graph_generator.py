"""Tests for the tile-based graph extraction logic (unit-level).

Tests the pure functions from generate_nav_graph without needing DB or tiles.
"""

from __future__ import annotations

import json
import math

# Import the functions under test
from scripts.generate_nav_graph import (
    extract_outdoor_from_seed,
    haversine,
    tile_to_lonlat,
)


class TestTileToLonLat:
    """Verify coordinate conversion from tile-local to WGS-84."""

    def test_tile_origin(self):
        """Pixel (0, 0) should map to the top-left corner of the tile."""
        lon, lat = tile_to_lonlat(16, 52036, 28855, 0, 0)
        # Top-left corner of z16/52036/28855
        assert 105.84 < lon < 105.85
        assert 21.005 < lat < 21.01

    def test_tile_center(self):
        """Pixel (2048, 2048) should map to the center of the tile."""
        lon, lat = tile_to_lonlat(16, 52036, 28855, 2048, 2048)
        assert 105.84 < lon < 105.85
        assert 21.002 < lat < 21.008

    def test_known_campus_point(self):
        """Verify a known point converts to expected HUST campus area."""
        lon, lat = tile_to_lonlat(16, 52036, 28855, -80, 2843)
        assert abs(lon - 105.8421783) < 0.001
        assert abs(lat - 21.0040403) < 0.001

    def test_symmetry_across_extent(self):
        """Pixel extent should map to the right/bottom tile boundary."""
        lon_left, lat_top = tile_to_lonlat(16, 52036, 28855, 0, 0)
        lon_right, lat_bot = tile_to_lonlat(16, 52036, 28855, 4096, 4096)
        # Right edge should be same as left edge of tile x+1
        lon_next, lat_next = tile_to_lonlat(16, 52037, 28856, 0, 0)
        assert abs(lon_right - lon_next) < 1e-6
        assert abs(lat_bot - lat_next) < 1e-6


class TestHaversine:
    def test_zero_distance(self):
        assert haversine(21.0, 105.0, 21.0, 105.0) == 0.0

    def test_known_distance(self):
        # ~1km between two campus-scale points
        d = haversine(21.000, 105.845, 21.009, 105.845)
        assert 990 < d < 1010  # ~1000m for 0.009° latitude

    def test_commutative(self):
        d1 = haversine(21.0, 105.0, 21.01, 105.01)
        d2 = haversine(21.01, 105.01, 21.0, 105.0)
        assert abs(d1 - d2) < 1e-6

    def test_large_distance(self):
        # Hanoi to HCMC is ~1200 km
        d = haversine(21.0285, 105.8542, 10.8231, 106.6297)
        assert 1_100_000 < d < 1_300_000


class TestSeedExtraction:
    def test_extract_outdoor_from_seed_linestring(self, tmp_path):
        seed_path = tmp_path / "graph_seed.json"
        seed_path.write_text(
            json.dumps(
                {
                    "pathways": [
                        {
                            "highway": "footway",
                            "weight_factor": 1.0,
                            "geometry": {
                                "type": "LineString",
                                "coordinates": [
                                    [105.845, 21.005],
                                    [105.846, 21.006],
                                ],
                            },
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )

        nodes, edges = extract_outdoor_from_seed(str(seed_path))
        assert len(nodes) == 2
        assert len(edges) == 1
        assert edges[0][3] == "footway"
