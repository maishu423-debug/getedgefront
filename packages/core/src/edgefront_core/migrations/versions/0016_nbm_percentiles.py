"""v3 Phase 14: nbm_percentiles (NBM NBP probabilistic max/min, 120 days).

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-05
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "nbm_percentiles",
        sa.Column(
            "station_id",
            sa.String(8),
            sa.ForeignKey("stations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("cycle_time", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("valid_end", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("kind", sa.String(3), nullable=False),
        sa.Column("fhr", sa.Integer(), nullable=False),
        *[
            sa.Column(c, sa.Integer(), nullable=True)
            for c in ("mean_f", "sd_f", "p10_f", "p25_f", "p50_f", "p75_f", "p90_f")
        ],
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('max', 'min')", name="ck_nbm_percentiles_kind"),
    )


def downgrade() -> None:
    op.drop_table("nbm_percentiles")
