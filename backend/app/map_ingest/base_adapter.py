"""Base adapter interface for map source adapters.

All adapters convert a source-specific input into a standardized staging
representation (list of dicts per entity type) that the import pipeline
can load into the database transactionally.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any


@dataclass
class StagingData:
    """Intermediate representation produced by adapters.

    Each list contains dicts matching the canonical entity schema,
    ready for bulk insertion into the database.
    """

    buildings: list[dict[str, Any]] = field(default_factory=list)
    floors: list[dict[str, Any]] = field(default_factory=list)
    rooms: list[dict[str, Any]] = field(default_factory=list)
    facilities: list[dict[str, Any]] = field(default_factory=list)
    entrances: list[dict[str, Any]] = field(default_factory=list)
    pathways: list[dict[str, Any]] = field(default_factory=list)
    attribution: dict[str, Any] = field(default_factory=dict)
    manifest: dict[str, Any] = field(default_factory=dict)

    @property
    def summary(self) -> dict[str, int]:
        return {
            "buildings": len(self.buildings),
            "floors": len(self.floors),
            "rooms": len(self.rooms),
            "facilities": len(self.facilities),
            "entrances": len(self.entrances),
            "pathways": len(self.pathways),
        }


class BaseAdapter(abc.ABC):
    """Abstract base class for map source adapters."""

    @abc.abstractmethod
    def adapter_name(self) -> str:
        """Return human-readable adapter name."""
        ...

    @abc.abstractmethod
    def load(self, source_path: str) -> StagingData:
        """Load source data and return staging representation.

        Args:
            source_path: path to source data directory or file.

        Returns:
            StagingData with all entity lists populated.

        Raises:
            ValueError: if source data is invalid or incomplete.
            FileNotFoundError: if source path doesn't exist.
        """
        ...

    def validate_staging(self, data: StagingData) -> list[str]:
        """Run adapter-level validation on staging data.

        Returns list of error messages (empty = valid).
        Override in subclasses for adapter-specific checks.
        """
        errors = []
        if not data.buildings:
            errors.append("No buildings in staging data.")
        if not data.attribution:
            errors.append("Attribution metadata is missing.")
        return errors
