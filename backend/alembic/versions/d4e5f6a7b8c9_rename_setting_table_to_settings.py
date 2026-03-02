"""rename setting table to settings

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-03-01 11:15:00.000000
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str]] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Rename legacy `setting` table to canonical `settings` table."""
    op.execute(
        """
        DO $$
        BEGIN
          IF to_regclass('public.setting') IS NOT NULL
             AND to_regclass('public.settings') IS NULL THEN
            ALTER TABLE setting RENAME TO settings;
          END IF;
        END $$;
        """
    )


def downgrade() -> None:
    """Revert `settings` table name to `setting`."""
    op.execute(
        """
        DO $$
        BEGIN
          IF to_regclass('public.settings') IS NOT NULL
             AND to_regclass('public.setting') IS NULL THEN
            ALTER TABLE settings RENAME TO setting;
          END IF;
        END $$;
        """
    )
