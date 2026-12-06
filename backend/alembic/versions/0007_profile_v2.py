"""Profile v2: RIASEC interests and work styles

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-06 01:00:00.000000

Local data is test data, so profiles (and what hangs off them) are emptied.
The legacy columns stay, nullable, until the old pipeline is removed.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("TRUNCATE TABLE chat_messages, recommendations, profiles CASCADE")
    op.add_column("profiles", sa.Column("riasec", postgresql.JSONB(), nullable=False))
    op.add_column("profiles", sa.Column("interest_answers", postgresql.JSONB(), nullable=True))
    op.add_column("profiles", sa.Column("work_styles", postgresql.JSONB(), nullable=False))
    op.alter_column("profiles", "interests", nullable=True)
    op.alter_column("profiles", "personality", nullable=True)
    op.alter_column("profiles", "constraints", nullable=True)


def downgrade() -> None:
    # v2 profiles have no legacy values; give them neutral ones before
    # restoring NOT NULL.
    op.execute("UPDATE profiles SET interests = '[]'::jsonb WHERE interests IS NULL")
    op.execute("UPDATE profiles SET personality = '{}'::jsonb WHERE personality IS NULL")
    op.alter_column("profiles", "personality", nullable=False)
    op.alter_column("profiles", "interests", nullable=False)
    op.drop_column("profiles", "work_styles")
    op.drop_column("profiles", "interest_answers")
    op.drop_column("profiles", "riasec")
