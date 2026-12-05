"""v3 Phase 13: climate history and normals from RCC-ACIS.

`stations.climate_source` is the ACIS id used for each station (the NWS threaded record, e.g.
"NYCthr", where one exists; else the ICAO). `climate_daily` holds daily max/min/precip/snow since
the record began; `climate_normals` the 1991-2020 daily normals per calendar day.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-05
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _station_fk() -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(
        "station_id",
        sa.String(8),
        sa.ForeignKey("stations.id", ondelete="CASCADE"),
        primary_key=True,
    )


def upgrade() -> None:
    with op.batch_alter_table("stations") as b:
        b.add_column(sa.Column("climate_source", sa.String(12), nullable=True))
    op.create_table(
        "climate_daily",
        _station_fk(),
        sa.Column("date", sa.Date(), primary_key=True),
        sa.Column("max_f", sa.Integer(), nullable=True),
        sa.Column("min_f", sa.Integer(), nullable=True),
        sa.Column("precip_in", sa.Numeric(6, 2), nullable=True),
        sa.Column("precip_trace", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("snow_in", sa.Numeric(6, 1), nullable=True),
        sa.Column("snow_trace", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("source_sid", sa.String(12), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "climate_normals",
        _station_fk(),
        sa.Column("month", sa.Integer(), primary_key=True),
        sa.Column("day", sa.Integer(), primary_key=True),
        sa.Column("max_f", sa.Integer(), nullable=True),
        sa.Column("min_f", sa.Integer(), nullable=True),
        sa.Column("precip_in", sa.Numeric(6, 2), nullable=True),
        sa.Column("source_sid", sa.String(12), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("climate_normals")
    op.drop_table("climate_daily")
    with op.batch_alter_table("stations") as b:
        b.drop_column("climate_source")
