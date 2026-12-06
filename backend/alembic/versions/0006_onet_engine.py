"""O*NET reference tables for the deterministic career engine

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-06 00:00:00.000000

Reference data only; the app loads it from the committed snapshot on first
start. Profile, recommendation and course-cache changes land in later
migrations so the app keeps working after every commit.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "onet_occupations",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("family", sa.Text(), nullable=False),
        sa.Column("job_zone", sa.Integer(), nullable=False),
        sa.Column("interests", postgresql.JSONB(), nullable=False),
        sa.Column("tasks", postgresql.JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_table(
        "onet_elements",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "onet_work_styles",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "onet_occupation_elements",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("element_id", sa.Text(), nullable=False),
        sa.Column("im", sa.Float(), nullable=False),
        sa.Column("lv", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("code", "element_id"),
        sa.ForeignKeyConstraint(["code"], ["onet_occupations.code"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["element_id"], ["onet_elements.id"], ondelete="CASCADE"),
    )
    op.create_table(
        "onet_occupation_work_styles",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("style_id", sa.Text(), nullable=False),
        sa.Column("im", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("code", "style_id"),
        sa.ForeignKeyConstraint(["code"], ["onet_occupations.code"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["style_id"], ["onet_work_styles.id"], ondelete="CASCADE"),
    )
    op.create_table(
        "onet_tech",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("example", sa.Text(), nullable=False),
        sa.Column("commodity", sa.Text(), nullable=False),
        sa.Column("hot", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["code"], ["onet_occupations.code"], ondelete="CASCADE"),
    )
    op.create_index("ix_onet_tech_code", "onet_tech", ["code"])
    op.create_index("ix_onet_tech_lower_example", "onet_tech", [sa.text("lower(example)")])
    op.create_table(
        "onet_meta",
        sa.Column("release", sa.Text(), nullable=False),
        sa.Column(
            "loaded_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("release"),
    )


def downgrade() -> None:
    op.drop_table("onet_meta")
    op.drop_index("ix_onet_tech_lower_example", table_name="onet_tech")
    op.drop_index("ix_onet_tech_code", table_name="onet_tech")
    op.drop_table("onet_tech")
    op.drop_table("onet_occupation_work_styles")
    op.drop_table("onet_occupation_elements")
    op.drop_table("onet_work_styles")
    op.drop_table("onet_elements")
    op.drop_table("onet_occupations")
