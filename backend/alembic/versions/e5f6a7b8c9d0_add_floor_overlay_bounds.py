"""add floor overlay bounds

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-03-01 11:25:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, Sequence[str]] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("floors", sa.Column("overlay_min_lon", sa.Float(), nullable=True))
    op.add_column("floors", sa.Column("overlay_min_lat", sa.Float(), nullable=True))
    op.add_column("floors", sa.Column("overlay_max_lon", sa.Float(), nullable=True))
    op.add_column("floors", sa.Column("overlay_max_lat", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("floors", "overlay_max_lat")
    op.drop_column("floors", "overlay_max_lon")
    op.drop_column("floors", "overlay_min_lat")
    op.drop_column("floors", "overlay_min_lon")
