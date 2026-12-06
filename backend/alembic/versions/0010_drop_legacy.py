"""Drop the legacy engine's structures

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-06 04:00:00.000000

The O*NET engine replaced the curated careers table, its proposal and admin columns, the
Big Five and interests columns on profiles, and the users table. Echelon is anonymous:
profiles have no owner, so profiles.user_id and users go too. The downgrade recreates the
structures empty (profiles get a placeholder user each so user_id can be NOT NULL again).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_LEVELS = ("low", "medium", "high")
_SOURCES = ("onet", "manual", "llm_proposed")


def upgrade() -> None:
    # Dropping the table takes its trigger, indexes and foreign keys with it.
    op.drop_table("careers")
    op.execute("DROP FUNCTION IF EXISTS set_careers_updated_at()")
    for enum in ("difficulty_level", "growth_potential_level", "career_source"):
        op.execute(f"DROP TYPE IF EXISTS {enum}")

    op.drop_column("profiles", "interests")
    op.drop_column("profiles", "personality")
    op.drop_column("profiles", "constraints")
    op.drop_constraint("profiles_user_id_fkey", "profiles", type_="foreignkey")
    op.drop_column("profiles", "user_id")
    op.drop_table("users")


def downgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Anonymous profiles get one placeholder user each, so user_id can be NOT NULL again.
    op.add_column("profiles", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.execute("UPDATE profiles SET user_id = id")
    op.execute("INSERT INTO users (id) SELECT id FROM profiles")
    op.alter_column("profiles", "user_id", nullable=False)
    op.create_foreign_key("profiles_user_id_fkey", "profiles", "users", ["user_id"], ["id"])

    op.add_column("profiles", sa.Column("constraints", postgresql.JSONB(), nullable=True))
    op.add_column("profiles", sa.Column("personality", postgresql.JSONB(), nullable=True))
    op.add_column("profiles", sa.Column("interests", postgresql.JSONB(), nullable=True))

    levels = postgresql.ENUM(*_LEVELS, name="difficulty_level", create_type=False)
    growth = postgresql.ENUM(*_LEVELS, name="growth_potential_level", create_type=False)
    source = postgresql.ENUM(*_SOURCES, name="career_source", create_type=False)
    for enum in (
        postgresql.ENUM(*_LEVELS, name="difficulty_level"),
        postgresql.ENUM(*_LEVELS, name="growth_potential_level"),
        postgresql.ENUM(*_SOURCES, name="career_source"),
    ):
        enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "careers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("required_skills", postgresql.JSONB(), nullable=False),
        sa.Column("optional_skills", postgresql.JSONB(), nullable=False),
        sa.Column("personality_fit", postgresql.JSONB(), nullable=False),
        sa.Column("difficulty", levels, nullable=False),
        sa.Column("growth_potential", growth, nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("source", source, nullable=False, server_default="manual"),
        sa.Column("onet_soc_code", sa.Text(), nullable=True),
        sa.Column("external_url", sa.Text(), nullable=True),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("proposed_for_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("slug"),
        sa.ForeignKeyConstraint(
            ["proposed_for_profile_id"], ["profiles.id"], name="fk_careers_proposed_for_profile"
        ),
    )
    op.create_index(
        "ix_careers_onet_soc_code",
        "careers",
        ["onet_soc_code"],
        unique=True,
        postgresql_where=sa.text("onet_soc_code IS NOT NULL"),
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION set_careers_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_careers_updated_at
        BEFORE UPDATE ON careers
        FOR EACH ROW EXECUTE FUNCTION set_careers_updated_at()
        """
    )
