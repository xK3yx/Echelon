import asyncio
import os
import pathlib

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://echelon:echelon@localhost:5432/echelon")

from app.database import Base, get_db  # noqa: E402
from app.engine import normalise  # noqa: E402
from app.engine.load import load_onet_if_empty  # noqa: E402
from app.main import app  # noqa: E402


def _test_database_url() -> str:
    """TEST_DATABASE_URL, or DATABASE_URL with the database name suffixed `_test`."""
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit
    url = make_url(os.environ["DATABASE_URL"])
    return url.set(database=f"{url.database}_test").render_as_string(hide_password=False)


# Tests never touch the dev database: loading fixture data there would leave
# state (e.g. an `onet_meta` row) that blocks the real snapshot from loading.
_DB_URL = _test_database_url()


def _assert_safe_to_reset(test_url: str, dev_url: str) -> None:
    """Refuse to DROP SCHEMA on anything that could be the dev database."""
    test_name = make_url(test_url).database
    dev_name = make_url(dev_url).database
    if not test_name or not test_name.endswith("_test") or test_name == dev_name:
        raise pytest.UsageError(
            f"Refusing to reset database {test_name!r}: the test database name must end in "
            f"'_test' and differ from DATABASE_URL's database ({dev_name!r}). "
            "Fix TEST_DATABASE_URL (or DATABASE_URL)."
        )


async def _reset_test_database() -> None:
    _assert_safe_to_reset(_DB_URL, os.environ["DATABASE_URL"])
    url = make_url(_DB_URL)
    admin = await asyncpg.connect(
        host=url.host,
        port=url.port or 5432,
        user=url.username,
        password=url.password,
        database="postgres",
    )
    try:
        exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", url.database)
        if not exists:
            await admin.execute(f'CREATE DATABASE "{url.database}"')
    finally:
        await admin.close()

    e = create_async_engine(_DB_URL)
    try:
        async with e.begin() as conn:
            await conn.execute(text("DROP SCHEMA public CASCADE"))
            await conn.execute(text("CREATE SCHEMA public"))
            await conn.run_sync(Base.metadata.create_all)
    finally:
        await e.dispose()


@pytest.fixture(scope="session", autouse=True)
def _test_database():
    """Create (if missing) and reset the test database once per session."""
    asyncio.run(_reset_test_database())


@pytest.fixture
async def engine():
    e = create_async_engine(_DB_URL)
    async with e.begin() as conn:
        # create_all is idempotent: skips tables that already exist
        await conn.run_sync(Base.metadata.create_all)
    yield e
    await e.dispose()


@pytest.fixture
async def db(engine) -> AsyncSession:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session


_WORK_STYLES = [
    ("1.D.1.a", "Innovation"),
    ("1.D.1.c", "Intellectual Curiosity"),
    ("1.D.1.d", "Tolerance for Ambiguity"),
    ("1.D.1.i", "Leadership Orientation"),
    ("1.D.2.c", "Empathy"),
    ("1.D.2.d", "Cooperation"),
    ("1.D.2.e", "Optimism"),
    ("1.D.2.f", "Social Orientation"),
]


@pytest.fixture
async def work_styles(db: AsyncSession):
    """Make sure the 8 O*NET work styles exist (the test DB is not auto-loaded)."""
    await db.execute(
        text(
            "INSERT INTO onet_work_styles (id, name) VALUES (:id, :name) "
            "ON CONFLICT (id) DO NOTHING"
        ),
        [{"id": i, "name": n} for i, n in _WORK_STYLES],
    )
    await db.commit()


@pytest.fixture
async def client(db: AsyncSession, work_styles) -> AsyncClient:
    async def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def session_factory(engine):
    """Session factory over the test database with the O*NET tables emptied."""
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _empty() -> None:
        async with factory() as s:
            for table in (
                # routes data first: a leftover would not fit another snapshot
                "onet_cip",
                "cip_programs",
                "onet_education",
                "onet_training",
                "onet_apprenticeship",
                "onet_titles",
                "onet_tech",
                "onet_occupation_work_styles",
                "onet_occupation_elements",
                "onet_occupations",
                "onet_work_styles",
                "onet_elements",
                "onet_meta",
                "course_cache",  # a list one test cached would answer the next
            ):
                await s.execute(text(f"DELETE FROM {table}"))
            await s.commit()

    await _empty()
    yield factory
    await _empty()


FIXTURE = pathlib.Path(__file__).resolve().parent / "fixtures" / "onet_small.json.gz"

STYLE_IDS = [i for i, _ in _WORK_STYLES]

# A profile that is strong-eligible on the 30-occupation fixture (masters, so the education gate
# leaves every strong-eligible career in play). Shared by the API, PDF, chat and pipeline tests.
PROFILE = {
    "skills": ["Python", "statistics", "computers", "analysis", "writing reports"],
    "education_level": "masters",
    "riasec_direct": {"R": 2, "I": 7, "A": 3, "S": 2, "E": 3, "C": 6},
    "work_styles": dict.fromkeys(STYLE_IDS, 4),
}


@pytest.fixture
def basic_gaps(monkeypatch):
    """PROFILE's skills cover every specialist element the fixture careers need, which leaves
    them no gaps. Tests of learning paths list the basic skills again so there is a path."""
    monkeypatch.setattr("app.engine.evidence.BASIC_ELEMENTS", frozenset())


@pytest.fixture
async def db_with_fixture(session_factory):
    """An AsyncSession over the test database loaded with the 30-occupation fixture."""
    normalise.reset_cache()
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as session:
        yield session
    normalise.reset_cache()
