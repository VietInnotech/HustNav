"""Building model."""

from __future__ import annotations

from geoalchemy2 import Geometry
from sqlalchemy import Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin


class Building(Base, TimestampMixin):
    __tablename__ = "buildings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    name_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    name_en: Mapped[str | None] = mapped_column(String(200), nullable=True)
    type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    coordinate_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    coordinate_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # PostGIS geometry — populated from coordinate_lat/lon by migration.
    geom = mapped_column(Geometry(geometry_type="POINT", srid=4326), nullable=True)

    # Source ID from hustmap for traceability
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)

    floors = relationship(
        "Floor", back_populates="building", cascade="all, delete-orphan"
    )
    rooms = relationship(
        "Room", back_populates="building", cascade="all, delete-orphan"
    )
