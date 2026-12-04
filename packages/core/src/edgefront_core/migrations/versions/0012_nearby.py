"""v3 Phase 12: nearby stations. `stations.role` ('settlement' | 'nearby') and `nearby_links`.

Neighbours are rows in `stations` (role 'nearby', active false) so their METARs and 5-minute
readings reuse the existing tables and foreign keys; `active` keeps meaning "a settlement
station on the board". `nearby_links` holds the reviewed list (data/nearby.yaml): one row per
(settlement station, neighbour) with rank, distance and bearing.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-04
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("stations") as b:
        b.add_column(sa.Column("role", sa.String(12), nullable=False, server_default="settlement"))
        b.create_check_constraint("ck_stations_role", "role IN ('settlement', 'nearby')")
    op.create_table(
        "nearby_links",
        sa.Column(
            "settlement_id",
            sa.String(8),
            sa.ForeignKey("stations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "neighbour_id",
            sa.String(8),
            sa.ForeignKey("stations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("distance_km", sa.Float(), nullable=False),
        sa.Column("bearing_deg", sa.Float(), nullable=False),
        sa.Column("network", sa.String(16), nullable=True),
        sa.Column("five_minute", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_nearby_links_neighbour", "nearby_links", ["neighbour_id"])


def downgrade() -> None:
    op.drop_index("ix_nearby_links_neighbour", table_name="nearby_links")
    op.drop_table("nearby_links")
    with op.batch_alter_table("stations") as b:
        b.drop_constraint("ck_stations_role", type_="check")
        b.drop_column("role")
