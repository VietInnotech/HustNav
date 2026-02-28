"""System settings key-value table.

Stores operational settings (kiosk origin node, sync interval, rate limits, etc.)
as a simple string-keyed table. Avoids schema churn for adding new settings.

Reference: FR-06 — system settings in Directus.
"""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin


class Setting(Base, TimestampMixin):
    """Single key-value setting row."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
