"""Education, training, CIP, apprenticeship and job-title tables

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-07 00:00:00.000000

Reference data for the Routes in and Find openings features. The tables are filled by the
app from the committed snapshot (a fresh database at first start, an existing one by the
empty-table check in `load_onet_if_empty`).
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def _code_fk() -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(["code"], ["onet_occupations.code"], ondelete="CASCADE")


def upgrade() -> None:
    op.create_table(
        "onet_education",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("category", sa.Integer(), nullable=False),
        sa.Column("share", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("code", "category"),
        _code_fk(),
    )
    op.create_table(
        "onet_training",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("scale", sa.Text(), nullable=False),
        sa.Column("category", sa.Integer(), nullable=False),
        sa.Column("share", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("code", "scale", "category"),
        sa.CheckConstraint("scale IN ('RW','PT','OJ')", name="ck_onet_training_scale"),
        _code_fk(),
    )
    op.create_table(
        "cip_programs",
        sa.Column("cip_code", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("cip_code"),
    )
    op.create_table(
        "onet_cip",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("cip_code", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("code", "cip_code"),
        _code_fk(),
        sa.ForeignKeyConstraint(["cip_code"], ["cip_programs.cip_code"], ondelete="CASCADE"),
    )
    op.create_table(
        "onet_apprenticeship",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("rapids_code", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("term_hours", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("code", "rapids_code", "title"),
        _code_fk(),
    )
    op.create_table(
        "onet_titles",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("code", "title"),
        _code_fk(),
    )


def downgrade() -> None:
    op.drop_table("onet_titles")
    op.drop_table("onet_apprenticeship")
    op.drop_table("onet_cip")
    op.drop_table("cip_programs")
    op.drop_table("onet_training")
    op.drop_table("onet_education")
