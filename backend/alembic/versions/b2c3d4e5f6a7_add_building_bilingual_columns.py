"""add building bilingual columns

Adds name_vi and name_en to the buildings table for bilingual support,
consistent with Room (name_vi/name_en) and Facility (label_vi/label_en).
Addresses AGENTS.md Invariant 3: bilingual runtime UX.

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-02-28 15:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str]] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add bilingual name columns to buildings."""
    op.add_column(
        "buildings",
        sa.Column("name_vi", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "buildings",
        sa.Column("name_en", sa.String(length=200), nullable=True),
    )
    # Populate name_vi from existing display_name as reasonable default
    op.execute(
        "UPDATE buildings SET name_vi = COALESCE(display_name, name) WHERE name_vi IS NULL"
    )


def downgrade() -> None:
    """Remove bilingual name columns from buildings."""
    op.drop_column("buildings", "name_en")
    op.drop_column("buildings", "name_vi")
