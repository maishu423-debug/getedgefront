"""v3 Phase 14: forecast_dailies (each forecast's daily high/low per station, 120 days).

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-05
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "forecast_dailies",
        sa.Column(
            "station_id",
            sa.String(8),
            sa.ForeignKey("stations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("source", sa.String(8), primary_key=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("target_date", sa.Date(), primary_key=True),
        sa.Column("kind", sa.String(4), primary_key=True),
        sa.Column("value_f", sa.Float(), nullable=False),
        sa.Column("steps", sa.Integer(), nullable=False),
        sa.Column("lead_days", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('high', 'low')", name="ck_forecast_dailies_kind"),
    )
    op.create_index("ix_forecast_dailies_target", "forecast_dailies", ["station_id", "target_date"])


def downgrade() -> None:
    op.drop_index("ix_forecast_dailies_target", table_name="forecast_dailies")
    op.drop_table("forecast_dailies")
