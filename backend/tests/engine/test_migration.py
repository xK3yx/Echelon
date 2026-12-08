import os
import subprocess
import sys
from pathlib import Path

import asyncpg
import pytest
from sqlalchemy.engine import make_url

from tests.conftest import _DB_URL, _assert_safe_to_reset

BACKEND = Path(__file__).resolve().parents[2]
ONET_TABLES = {
    "onet_occupations",
    "onet_elements",
    "onet_occupation_elements",
    "onet_work_styles",
    "onet_occupation_work_styles",
    "onet_tech",
    "onet_meta",
    "onet_education",
    "onet_training",
    "onet_cip",
    "onet_apprenticeship",
    "onet_titles",
    "cip_programs",
}


def _alembic(url: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": url}
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


async def _connect(database: str):
    u = make_url(_DB_URL)
    return await asyncpg.connect(
        host=u.host, port=u.port or 5432, user=u.username, password=u.password, database=database
    )


async def _onet_tables(database: str) -> set[str]:
    conn = await _connect(database)
    try:
        rows = await conn.fetch(
            "SELECT tablename FROM pg_tables "
            "WHERE schemaname = 'public' "
            "AND (tablename LIKE 'onet_%' OR tablename = 'cip_programs')"
        )
    finally:
        await conn.close()
    return {r["tablename"] for r in rows}


V2_COLUMNS = {"riasec", "interest_answers", "work_styles"}
LEGACY_COLUMNS = {"interests", "personality", "constraints"}


async def _profile_columns(database: str) -> dict[str, str]:
    """Column name -> is_nullable for the profiles table."""
    conn = await _connect(database)
    try:
        rows = await conn.fetch(
            "SELECT column_name, is_nullable FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'profiles'"
        )
    finally:
        await conn.close()
    return {r["column_name"]: r["is_nullable"] for r in rows}


async def test_migration_0007_reshapes_profiles_and_round_trips():
    scratch = f"{make_url(_DB_URL).database}_migrations07"
    admin = await _connect("postgres")
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}"')
        await admin.execute(f'CREATE DATABASE "{scratch}"')
        url = make_url(_DB_URL).set(database=scratch).render_as_string(hide_password=False)
        try:
            _alembic(url, "upgrade", "0006")
            before = await _profile_columns(scratch)
            assert not V2_COLUMNS & set(before)
            assert all(before[c] == "NO" for c in ("interests", "personality"))
            _alembic(url, "upgrade", "0009")
            after = await _profile_columns(scratch)
            assert V2_COLUMNS <= set(after) and LEGACY_COLUMNS <= set(after)
            assert after["interest_answers"] == "YES"
            assert all(after[c] == "YES" for c in LEGACY_COLUMNS)
            assert after["riasec"] == "NO" and after["work_styles"] == "NO"
            _alembic(url, "downgrade", "0006")
            assert await _profile_columns(scratch) == before
            _alembic(url, "upgrade", "0009")
            assert await _profile_columns(scratch) == after
        finally:
            await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
    finally:
        await admin.close()


async def test_migration_0006_upgrades_downgrades_and_upgrades_again():
    scratch = f"{make_url(_DB_URL).database}_migrations"
    admin = await _connect("postgres")
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}"')
        await admin.execute(f'CREATE DATABASE "{scratch}"')
        url = make_url(_DB_URL).set(database=scratch).render_as_string(hide_password=False)
        try:
            _alembic(url, "upgrade", "head")
            assert await _onet_tables(scratch) == ONET_TABLES
            _alembic(url, "downgrade", "0005")
            assert await _onet_tables(scratch) == set()
            _alembic(url, "upgrade", "head")
            assert await _onet_tables(scratch) == ONET_TABLES
        finally:
            await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
    finally:
        await admin.close()


@pytest.mark.parametrize(
    "test_url,dev_url",
    [
        ("postgresql+asyncpg://u:p@h/echelon", "postgresql+asyncpg://u:p@h/echelon"),
        ("postgresql+asyncpg://u:p@h/echelon_test", "postgresql+asyncpg://u:p@h/echelon_test"),
        ("postgresql+asyncpg://u:p@h/other", "postgresql+asyncpg://u:p@h/echelon"),
    ],
)
def test_reset_guard_refuses_unsafe_targets(test_url, dev_url):
    with pytest.raises(pytest.UsageError, match="Refusing to reset"):
        _assert_safe_to_reset(test_url, dev_url)


def test_reset_guard_allows_a_suffixed_test_database():
    _assert_safe_to_reset(
        "postgresql+asyncpg://u:p@h/echelon_test", "postgresql+asyncpg://u:p@h/echelon"
    )


async def _course_cache_columns(database: str) -> set[str]:
    conn = await _connect(database)
    try:
        rows = await conn.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'course_cache'"
        )
        idx = await conn.fetch(
            "SELECT indexdef FROM pg_indexes WHERE tablename = 'course_cache' "
            "AND indexdef LIKE '%UNIQUE%'"
        )
    finally:
        await conn.close()
    cols = {r["column_name"] for r in rows}
    unique_on = {c for c in cols if any(f"({c})" in r["indexdef"] for r in idx)}
    return cols | {f"unique:{c}" for c in unique_on}


async def test_migration_0008_renames_course_cache_key_and_round_trips():
    scratch = f"{make_url(_DB_URL).database}_migrations08"
    admin = await _connect("postgres")
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}"')
        await admin.execute(f'CREATE DATABASE "{scratch}"')
        url = make_url(_DB_URL).set(database=scratch).render_as_string(hide_password=False)
        try:
            _alembic(url, "upgrade", "0007")
            before = await _course_cache_columns(scratch)
            assert {"career_slug", "unique:career_slug"} <= before and "query_key" not in before
            _alembic(url, "upgrade", "head")
            after = await _course_cache_columns(scratch)
            assert {"query_key", "unique:query_key"} <= after and "career_slug" not in after
            _alembic(url, "downgrade", "0007")
            assert await _course_cache_columns(scratch) == before
            _alembic(url, "upgrade", "head")
            assert await _course_cache_columns(scratch) == after
        finally:
            await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
    finally:
        await admin.close()


async def _steering_column(database: str) -> dict | None:
    conn = await _connect(database)
    try:
        row = await conn.fetchrow(
            "SELECT is_nullable, column_default, data_type FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'recommendations' "
            "AND column_name = 'steering'"
        )
    finally:
        await conn.close()
    return dict(row) if row else None


async def test_migration_0009_adds_recommendation_steering_and_round_trips():
    scratch = f"{make_url(_DB_URL).database}_migrations09"
    admin = await _connect("postgres")
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}"')
        await admin.execute(f'CREATE DATABASE "{scratch}"')
        url = make_url(_DB_URL).set(database=scratch).render_as_string(hide_password=False)
        try:
            _alembic(url, "upgrade", "0008")
            assert await _steering_column(scratch) is None
            _alembic(url, "upgrade", "head")
            after = await _steering_column(scratch)
            assert after is not None
            assert after["is_nullable"] == "NO" and after["data_type"] == "jsonb"
            assert "'[]'" in after["column_default"]
            _alembic(url, "downgrade", "0008")
            assert await _steering_column(scratch) is None
            _alembic(url, "upgrade", "head")
            assert await _steering_column(scratch) == after
        finally:
            await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
    finally:
        await admin.close()


LEGACY_TABLES = {"careers", "users"}
LEGACY_TYPES = {"difficulty_level", "growth_potential_level", "career_source"}


async def _legacy_state(database: str) -> dict:
    conn = await _connect(database)
    try:
        tables = {
            r["tablename"]
            for r in await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        }
        types = {r["typname"] for r in await conn.fetch("SELECT typname FROM pg_type")}
        cols = {
            r["column_name"]
            for r in await conn.fetch(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'profiles'"
            )
        }
        functions = {r["proname"] for r in await conn.fetch("SELECT proname FROM pg_proc")}
    finally:
        await conn.close()
    return {
        "tables": LEGACY_TABLES & tables,
        "types": LEGACY_TYPES & types,
        "profile_legacy_columns": cols & (LEGACY_COLUMNS | {"user_id"}),
        "trigger_function": "set_careers_updated_at" in functions,
    }


async def test_migration_0010_drops_the_legacy_structures_and_round_trips():
    scratch = f"{make_url(_DB_URL).database}_migrations10"
    admin = await _connect("postgres")
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}"')
        await admin.execute(f'CREATE DATABASE "{scratch}"')
        url = make_url(_DB_URL).set(database=scratch).render_as_string(hide_password=False)
        try:
            _alembic(url, "upgrade", "0009")
            before = await _legacy_state(scratch)
            assert before == {
                "tables": LEGACY_TABLES,
                "types": LEGACY_TYPES,
                "profile_legacy_columns": LEGACY_COLUMNS | {"user_id"},
                "trigger_function": True,
            }

            conn = await _connect(scratch)
            try:  # a v2 profile with its user, as the old code created them
                await conn.execute(
                    "INSERT INTO users (id) VALUES ('00000000-0000-0000-0000-000000000001')"
                )
                await conn.execute(
                    "INSERT INTO profiles (id, user_id, skills, riasec, work_styles, "
                    "education_level) VALUES ('00000000-0000-0000-0000-000000000002', "
                    "'00000000-0000-0000-0000-000000000001', '[]', '{}', '{}', 'bachelors')"
                )
            finally:
                await conn.close()

            _alembic(url, "upgrade", "head")
            assert await _legacy_state(scratch) == {
                "tables": set(),
                "types": set(),
                "profile_legacy_columns": set(),
                "trigger_function": False,
            }
            conn = await _connect(scratch)
            try:
                assert await conn.fetchval("SELECT count(*) FROM profiles") == 1
            finally:
                await conn.close()

            _alembic(url, "downgrade", "0009")
            assert await _legacy_state(scratch) == before
            conn = await _connect(scratch)
            try:
                assert await conn.fetchval("SELECT count(*) FROM careers") == 0
                # Every profile has a user again, so user_id could be NOT NULL.
                assert (
                    await conn.fetchval(
                        "SELECT count(*) FROM profiles p JOIN users u ON u.id = p.user_id"
                    )
                    == 1
                )
            finally:
                await conn.close()

            _alembic(url, "upgrade", "head")
            assert (await _legacy_state(scratch))["tables"] == set()
        finally:
            await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
    finally:
        await admin.close()


async def _share_id_column(database: str) -> dict | None:
    conn = await _connect(database)
    try:
        row = await conn.fetchrow(
            "SELECT is_nullable, data_type FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'recommendations' "
            "AND column_name = 'share_id'"
        )
        unique = await conn.fetchval(
            "SELECT count(*) FROM pg_indexes WHERE tablename = 'recommendations' "
            "AND indexdef LIKE 'CREATE UNIQUE INDEX%(share_id)%'"
        )
    finally:
        await conn.close()
    return {**dict(row), "unique": unique == 1} if row else None


async def test_migration_0011_adds_a_unique_share_id_and_round_trips():
    scratch = f"{make_url(_DB_URL).database}_migrations11"
    admin = await _connect("postgres")
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}"')
        await admin.execute(f'CREATE DATABASE "{scratch}"')
        url = make_url(_DB_URL).set(database=scratch).render_as_string(hide_password=False)
        try:
            _alembic(url, "upgrade", "0010")
            assert await _share_id_column(scratch) is None
            _alembic(url, "upgrade", "head")
            after = await _share_id_column(scratch)
            assert after == {"is_nullable": "YES", "data_type": "text", "unique": True}
            _alembic(url, "downgrade", "0010")
            assert await _share_id_column(scratch) is None
            _alembic(url, "upgrade", "head")
            assert await _share_id_column(scratch) == after
        finally:
            await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
    finally:
        await admin.close()
