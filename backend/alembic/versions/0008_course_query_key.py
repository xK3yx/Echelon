"""Course cache keyed by query_key

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06 02:00:00.000000

Cache rows are now keyed by an arbitrary query key (``<soc code>|<element id>``
for learning-path steps) rather than a career slug. Same column, same unique
index, new name.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("course_cache", "career_slug", new_column_name="query_key")
    op.execute("ALTER INDEX ix_course_cache_career_slug RENAME TO ix_course_cache_query_key")


def downgrade() -> None:
    op.execute("ALTER INDEX ix_course_cache_query_key RENAME TO ix_course_cache_career_slug")
    op.alter_column("course_cache", "query_key", new_column_name="career_slug")
