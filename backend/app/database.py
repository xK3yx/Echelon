from collections.abc import AsyncGenerator

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


def database_target(raw: str) -> tuple[URL, dict]:
    """The asyncpg URL and connect arguments for a connection string as a host shows it.

    asyncpg does not understand libpq's `sslmode` or `channel_binding`, and its prepared
    statements break behind a transaction pooler, so a `-pooler` host is refused."""
    url = make_url(raw)
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+asyncpg")
    if "-pooler" in (url.host or "").split(".")[0]:
        raise SystemExit(
            f"Echelon: DATABASE_URL points at a pooled host ({url.host}). Use the direct "
            "connection string instead (in Neon, turn Connection pooling off; the host has "
            "no -pooler in it)."
        )
    sslmode = url.query.get("sslmode") or url.query.get("ssl")
    url = url.difference_update_query(["sslmode", "ssl", "channel_binding"])
    return url, {"ssl": sslmode} if sslmode and sslmode != "disable" else {}


_url, _connect_args = database_target(settings.database_url)
# pre_ping: a database that sleeps when idle (Neon) drops pooled connections.
engine = create_async_engine(
    _url, echo=settings.debug, connect_args=_connect_args, pool_pre_ping=True
)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
