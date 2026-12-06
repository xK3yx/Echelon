"""Share links use their own random id

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-06 12:00:00.000000

A share link used to carry the recommendation id, which every owner endpoint (steering, chat,
paths, the PDF and the profile) takes as its only credential. Public pages now use a separate
random `share_id`. Rows already public get a fresh one; links sent before this change stop
working, because they carried the owner's id.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("recommendations", sa.Column("share_id", sa.Text(), nullable=True))
    op.create_index("ix_recommendations_share_id", "recommendations", ["share_id"], unique=True)
    # gen_random_uuid() is built in from PostgreSQL 13 and is cryptographically random.
    op.execute(
        "UPDATE recommendations SET share_id = replace(gen_random_uuid()::text, '-', '') "
        "WHERE is_public"
    )


def downgrade() -> None:
    op.drop_index("ix_recommendations_share_id", table_name="recommendations")
    op.drop_column("recommendations", "share_id")
