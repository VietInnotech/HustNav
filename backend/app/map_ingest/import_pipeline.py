"""Import pipeline: validate staging data and activate via full rebuild.

The pipeline performs:
  1. Adapter loads source → StagingData
  2. Validate staging (adapter-level + cross-entity checks)
  3. Transactional full rebuild: clear canonical tables → bulk insert from staging
  4. Write graph seed file with entrance/pathway data for graph generation
  5. On failure: rollback — previous data remains intact.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.app.db import SessionLocal
from backend.app.map_ingest.base_adapter import BaseAdapter, StagingData
from backend.app.models import Building, Edge, Facility, Floor, Node, Room

log = logging.getLogger(__name__)

GRAPH_SEED_PATH = "data/staging/graph_seed.json"


class ImportValidationError(Exception):
    """Raised when staging data fails validation gates."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__(f"Import validation failed: {len(errors)} error(s)")


class ImportPipeline:
    """Orchestrates adapter → validate → staged rebuild → activate."""

    def __init__(self, adapter: BaseAdapter, *, session: Session | None = None):
        self.adapter = adapter
        self._external_session = session

    def run(self, source_path: str, *, dry_run: bool = False) -> dict[str, Any]:
        """Execute full import pipeline.

        Args:
            source_path: path to source data (adapter-specific).
            dry_run: if True, validate only without committing.

        Returns:
            Summary dict with counts and status.

        Raises:
            ImportValidationError: if staging data fails validation.
        """
        # Step 1: Load via adapter
        log.info("Loading source via %s adapter...", self.adapter.adapter_name())
        staging = self.adapter.load(source_path)
        log.info("Loaded staging data: %s", staging.summary)

        # Step 2: Validate
        errors = self._validate(staging)
        if errors:
            log.error("Validation failed with %d error(s):", len(errors))
            for e in errors:
                log.error("  - %s", e)
            raise ImportValidationError(errors)
        log.info("Staging validation passed.")

        if dry_run:
            log.info("DRY RUN — skipping activation.")
            return {"status": "dry_run", "staging": staging.summary}

        # Step 3: Activate (transactional full rebuild)
        session = self._external_session or SessionLocal()
        try:
            counts, graph_seed = self._activate(session, staging)
            if not self._external_session:
                session.commit()
                # Persist graph seed only after DB activation commit succeeds.
                self._write_graph_seed(graph_seed)
            else:
                # External sessions manage transaction boundaries externally.
                # Avoid writing a potentially stale seed file before caller commit.
                log.info("External session mode: skipped graph seed file write.")
            log.info("Import activated: %s", counts)
            return {"status": "activated", "counts": counts}
        except Exception:
            if not self._external_session:
                session.rollback()
            raise
        finally:
            if not self._external_session:
                session.close()

    def _validate(self, staging: StagingData) -> list[str]:
        """Run all validation gates on staging data."""
        errors: list[str] = []

        # Adapter-level validation
        errors.extend(self.adapter.validate_staging(staging))

        # Cross-entity referential checks
        building_ids = {b["bundle_id"] for b in staging.buildings}

        # Rooms must reference known buildings
        for room in staging.rooms:
            if room["building_bundle_id"] not in building_ids:
                errors.append(
                    f"Room {room.get('bundle_id')} references unknown building "
                    f"{room['building_bundle_id']}"
                )

        # Floors must reference known buildings
        for fl in staging.floors:
            if fl["building_bundle_id"] not in building_ids:
                errors.append(
                    f"Floor (building={fl['building_bundle_id']}, level={fl['level']}) "
                    f"references unknown building"
                )

        # Entrances must reference known buildings
        for ent in staging.entrances:
            if ent["building_bundle_id"] not in building_ids:
                errors.append(
                    f"Entrance {ent.get('bundle_id')} references unknown building "
                    f"{ent['building_bundle_id']}"
                )

        # Floor coverage: every building should have at least one floor
        floor_buildings = {fl["building_bundle_id"] for fl in staging.floors}
        for bid in building_ids:
            if bid not in floor_buildings:
                errors.append(f"Building {bid} has no floor entries.")

        # Attribution gate
        if not staging.attribution or not staging.attribution.get("sources"):
            errors.append("Attribution metadata is missing or has no sources.")

        return errors

    def _activate(
        self, session: Session, staging: StagingData
    ) -> tuple[dict[str, int], dict[str, Any]]:
        """Transactional full rebuild: clear existing + insert from staging.

        Order matters due to FK constraints:
          Delete: edges → nodes → rooms → facilities → floors → buildings
          Insert: buildings → floors → rooms → facilities

        Also writes a graph seed file with entrance/pathway data so that
        generate_nav_graph.py can build the outdoor network from imported
        source data when .pbf tiles are not available.
        """
        counts: dict[str, int] = {}

        # ── Clear existing data (FK-safe order) ──
        session.execute(delete(Edge))
        session.execute(delete(Room))
        session.execute(delete(Facility))
        session.execute(delete(Node))
        session.execute(delete(Floor))
        session.execute(delete(Building))
        session.flush()

        # ── Insert buildings ──
        bundle_to_db_building: dict[str, int] = {}
        for b in staging.buildings:
            building = Building(
                name=b["name"],
                code=b.get("code"),
                display_name=b.get("display_name"),
                type=b.get("type"),
                coordinate_lat=b.get("coordinate_lat"),
                coordinate_lon=b.get("coordinate_lon"),
                total_floor=b.get("total_floor"),
                image_url=b.get("image_url"),
                source_id=b.get("source_id"),
            )
            session.add(building)
            session.flush()
            bundle_to_db_building[b["bundle_id"]] = building.id
        counts["buildings"] = len(staging.buildings)

        # ── Insert floors ──
        bundle_floor_key_to_db: dict[tuple[str, int], int] = {}
        for fl in staging.floors:
            db_building_id = bundle_to_db_building.get(fl["building_bundle_id"])
            if db_building_id is None:
                continue
            floor = Floor(
                building_id=db_building_id,
                level=fl["level"],
                map_asset_path=fl.get("map_asset_ref"),
            )
            session.add(floor)
            session.flush()
            bundle_floor_key_to_db[(fl["building_bundle_id"], fl["level"])] = floor.id
        counts["floors"] = len(staging.floors)

        # ── Insert rooms ──
        for r in staging.rooms:
            db_building_id = bundle_to_db_building.get(r["building_bundle_id"])
            if db_building_id is None:
                continue
            floor_id = bundle_floor_key_to_db.get((r["building_bundle_id"], r["level"]))
            room = Room(
                building_id=db_building_id,
                floor_id=floor_id,
                room_code=r.get("room_code"),
                name_vi=r.get("name_vi"),
                name_en=r.get("name_en"),
                type=r.get("type"),
                capacity=r.get("capacity"),
                display_name=r.get("display_name"),
                source_id=r.get("source_id"),
            )
            session.add(room)
        session.flush()
        counts["rooms"] = len(staging.rooms)

        # ── Insert facilities ──
        for f in staging.facilities:
            facility = Facility(
                type=f["type"],
                label_vi=f.get("label_vi"),
                label_en=f.get("label_en"),
                display_name=f.get("display_name"),
                coordinate_lat=f.get("coordinate_lat"),
                coordinate_lon=f.get("coordinate_lon"),
                open_hours=f.get("open_hours"),
                source_id=f.get("source_id"),
            )
            session.add(facility)
        session.flush()
        counts["facilities"] = len(staging.facilities)

        # Build graph seed payload (persisted after successful commit).
        graph_seed = self._build_graph_seed(staging, bundle_to_db_building)
        counts["entrances"] = len(staging.entrances)
        counts["pathways"] = len(staging.pathways)

        return counts, graph_seed

    def _build_graph_seed(
        self,
        staging: StagingData,
        bundle_to_db_building: dict[str, int],
    ) -> dict[str, Any]:
        """Build graph seed payload from staging data."""
        seed: dict[str, Any] = {
            "entrances": [],
            "pathways": [],
        }

        for ent in staging.entrances:
            db_building_id = bundle_to_db_building.get(ent["building_bundle_id"])
            seed["entrances"].append(
                {
                    "building_id": db_building_id,
                    "building_bundle_id": ent["building_bundle_id"],
                    "label": ent.get("label"),
                    "level": ent.get("level", 1),
                    "coordinate_lon": ent.get("coordinate_lon"),
                    "coordinate_lat": ent.get("coordinate_lat"),
                }
            )

        for pw in staging.pathways:
            seed["pathways"].append(
                {
                    "bundle_id": pw.get("bundle_id"),
                    "highway": pw.get("highway"),
                    "level": pw.get("level"),
                    "indoor": pw.get("indoor"),
                    "weight_factor": pw.get("weight_factor"),
                    "geometry": pw.get("geometry"),
                }
            )

        return seed

    def _write_graph_seed(self, seed: dict[str, Any]) -> None:
        """Write entrance/pathway data to a JSON file for graph generation."""
        os.makedirs(os.path.dirname(GRAPH_SEED_PATH), exist_ok=True)
        with open(GRAPH_SEED_PATH, "w", encoding="utf-8") as f:
            json.dump(seed, f, indent=2, ensure_ascii=False)
        log.info(
            "Graph seed written: %d entrances, %d pathways → %s",
            len(seed["entrances"]),
            len(seed["pathways"]),
            GRAPH_SEED_PATH,
        )
