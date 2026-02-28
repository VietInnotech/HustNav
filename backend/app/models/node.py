"""Navigation graph node model."""

from __future__ import annotations

import enum

from geoalchemy2 import Geometry
from sqlalchemy import Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class GraphType(str, enum.Enum):
    ENTRANCE = "entrance"
    HALLWAY = "hallway"
    ROOM = "room"
    VERTICAL_TRANSIT = "vertical_transit"
    OUTDOOR = "outdoor"
    KIOSK = "kiosk"
    PARKING = "parking"


class Node(Base):
    __tablename__ = "nodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    graph_type: Mapped[str] = mapped_column(
        Enum(GraphType, name="graph_type_enum", create_constraint=True),
        nullable=False,
    )
    label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    x: Mapped[float] = mapped_column(Float, nullable=False, doc="Longitude")
    y: Mapped[float] = mapped_column(Float, nullable=False, doc="Latitude")

    # PostGIS geometry — populated from x/y by migration.
    geom = mapped_column(Geometry(geometry_type="POINT", srid=4326), nullable=True)

    floor_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("floors.id", ondelete="SET NULL"), nullable=True
    )
    building_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("buildings.id", ondelete="SET NULL"), nullable=True
    )
