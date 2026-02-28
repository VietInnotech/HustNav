"""Facility model (parkings, gates, etc.)."""

from __future__ import annotations

from geoalchemy2 import Geometry
from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin


class Facility(Base, TimestampMixin):
    __tablename__ = "facilities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    label_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    label_en: Mapped[str | None] = mapped_column(String(300), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    coordinate_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    coordinate_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    open_hours: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # PostGIS geometry — populated from coordinate_lat/lon by migration.
    geom = mapped_column(Geometry(geometry_type="POINT", srid=4326), nullable=True)

    # FK to navigation graph node (set after graph generation)
    node_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("nodes.id", ondelete="SET NULL"), nullable=True
    )

    # Source ID from hustmap for traceability
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)

    node = relationship("Node", foreign_keys=[node_id])
