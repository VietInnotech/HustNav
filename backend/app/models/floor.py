"""Floor model."""

from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin


class Floor(Base, TimestampMixin):
    __tablename__ = "floors"
    __table_args__ = (
        UniqueConstraint("building_id", "level", name="uq_floor_building_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    building_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False
    )
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    map_asset_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    overlay_min_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    overlay_min_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    overlay_max_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    overlay_max_lat: Mapped[float | None] = mapped_column(Float, nullable=True)

    building = relationship("Building", back_populates="floors")
    rooms = relationship("Room", back_populates="floor", cascade="all, delete-orphan")
