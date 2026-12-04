"""v3 Phase 12: venue 'polymarket_us' (Polymarket US, CFTC-regulated) next to 'polymarket'
(polymarket.com, international); they settle on different stations and rules (docs/venues.md).

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-04
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(sa.text("ALTER TYPE venue ADD VALUE IF NOT EXISTS 'polymarket_us'"))
    # SQLite (local/tests): the enum is a plain string column, nothing to change


def downgrade() -> None:
    # Postgres can't drop one value from an enum type; remove its rows, keep the value.
    op.execute(sa.text("DELETE FROM station_venues WHERE venue = 'polymarket_us'"))
