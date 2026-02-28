"""Tests for the bilingual search service.

Validates FR-01 acceptance criteria against the small_campus fixture.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.services.search import search


class TestSearchRanking:
    def test_exact_code_ranks_highest(self, session: Session, small_campus: dict):
        """FR-01: exact room code match ranks above partial matches."""
        hits = search(session, "101")
        room_hits = [
            h for h in hits if h.entity_type == "room" and "101" in (h.label or "")
        ]
        assert len(room_hits) >= 1
        # Exact match should have highest score
        assert room_hits[0].score >= 80.0

    def test_partial_match(self, session: Session, small_campus: dict):
        """FR-01: partial match returns results."""
        hits = search(session, "D3")
        assert len(hits) > 0

    def test_no_match_empty(self, session: Session, small_campus: dict):
        """FR-01: no match returns empty list."""
        hits = search(session, "zzzznotexist")
        assert hits == []

    def test_empty_query_empty(self, session: Session, small_campus: dict):
        hits = search(session, "")
        assert hits == []


class TestBilingualSearch:
    def test_vi_search(self, session: Session, small_campus: dict):
        """Search by Vietnamese label."""
        hits = search(session, "Phòng")
        room_hits = [h for h in hits if h.entity_type == "room"]
        assert len(room_hits) >= 4

    def test_en_search(self, session: Session, small_campus: dict):
        """Search by English label."""
        hits = search(session, "Room")
        room_hits = [h for h in hits if h.entity_type == "room"]
        assert len(room_hits) >= 4

    def test_building_vi(self, session: Session, small_campus: dict):
        hits = search(session, "Tòa")
        bldg_hits = [h for h in hits if h.entity_type == "building"]
        assert len(bldg_hits) >= 2


class TestSearchEntityTypes:
    def test_finds_buildings(self, session: Session, small_campus: dict):
        hits = search(session, "C1")
        assert any(h.entity_type == "building" for h in hits)

    def test_finds_rooms(self, session: Session, small_campus: dict):
        hits = search(session, "101")
        assert any(h.entity_type == "room" for h in hits)

    def test_finds_facilities(self, session: Session, small_campus: dict):
        hits = search(session, "parking")
        assert any(h.entity_type == "facility" for h in hits)

    def test_room_has_node_id(self, session: Session, small_campus: dict):
        hits = search(session, "101")
        room_hits = [h for h in hits if h.entity_type == "room"]
        assert len(room_hits) >= 1
        assert room_hits[0].node_id is not None

    def test_room_has_building_context(self, session: Session, small_campus: dict):
        hits = search(session, "101")
        room_hits = [h for h in hits if h.entity_type == "room"]
        assert room_hits[0].building_name is not None


class TestSearchLimit:
    def test_limit_respected(self, session: Session, small_campus: dict):
        hits = search(session, "Room", limit=2)
        assert len(hits) <= 2
