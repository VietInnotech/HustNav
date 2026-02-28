"""add postgis geometry columns

Revision ID: a1b2c3d4e5f6
Revises: 3817304842cc
Create Date: 2026-02-28 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str]] = "3817304842cc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add PostGIS geometry columns alongside existing lat/lon columns."""
    # Ensure PostGIS extension (should already exist from init-pg.sql)
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    # buildings.geom — Point geometry (SRID 4326 = WGS-84)
    op.execute(
        "ALTER TABLE buildings ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)"
    )
    # Populate from existing coordinate columns
    op.execute(
        "UPDATE buildings SET geom = ST_SetSRID(ST_MakePoint(coordinate_lon, coordinate_lat), 4326) "
        "WHERE coordinate_lat IS NOT NULL AND coordinate_lon IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_buildings_geom ON buildings USING GIST (geom)"
    )

    # facilities.geom — Point geometry
    op.execute(
        "ALTER TABLE facilities ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)"
    )
    op.execute(
        "UPDATE facilities SET geom = ST_SetSRID(ST_MakePoint(coordinate_lon, coordinate_lat), 4326) "
        "WHERE coordinate_lat IS NOT NULL AND coordinate_lon IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_facilities_geom ON facilities USING GIST (geom)"
    )

    # nodes.geom — Point geometry
    op.execute("ALTER TABLE nodes ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)")
    op.execute(
        "UPDATE nodes SET geom = ST_SetSRID(ST_MakePoint(x, y), 4326) "
        "WHERE x IS NOT NULL AND y IS NOT NULL"
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_nodes_geom ON nodes USING GIST (geom)")


def downgrade() -> None:
    """Remove geometry columns and indexes."""
    op.execute("DROP INDEX IF EXISTS ix_nodes_geom")
    op.execute("ALTER TABLE nodes DROP COLUMN IF EXISTS geom")

    op.execute("DROP INDEX IF EXISTS ix_facilities_geom")
    op.execute("ALTER TABLE facilities DROP COLUMN IF EXISTS geom")

    op.execute("DROP INDEX IF EXISTS ix_buildings_geom")
    op.execute("ALTER TABLE buildings DROP COLUMN IF EXISTS geom")
