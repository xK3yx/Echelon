"""Recommendation steering

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-06 03:00:00.000000

Each recommendation keeps the list of steering actions (more, less, restore) the user has
applied. The result is always the pure replay of that list over the engine's scores.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "recommendations",
        sa.Column(
            "steering",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("recommendations", "steering")
