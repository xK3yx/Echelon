"""Container entrypoint: wait for the DB, migrate, load O*NET once, then exec uvicorn.

Usage: python -m app.bootstrap -- uvicorn app.main:app --host 0.0.0.0 --port 8000

Migrations run here, once, before uvicorn starts, so multiple workers never
race each other.
"""

import asyncio
import logging
import os
import sys
from pathlib import Path

import asyncpg

logger = logging.getLogger("echelon.bootstrap")


async def wait_for_db(url: str, attempts: int = 30, delay_s: float = 1.0) -> None:
    from app.database import database_target

    parsed, connect_args = database_target(url)
    for attempt in range(1, attempts + 1):
        try:
            conn = await asyncpg.connect(
                host=parsed.host,
                port=parsed.port or 5432,
                user=parsed.username,
                password=parsed.password,
                database=parsed.database,
                timeout=5,
                **connect_args,
            )
            await conn.close()
            return
        except (TimeoutError, OSError, asyncpg.PostgresError):
            if attempt < attempts:
                await asyncio.sleep(delay_s)
    raise SystemExit(
        f"Echelon: cannot reach the database at {parsed.host}:{parsed.port or 5432} "
        f"after {attempts} tries. Is the postgres container running? "
        "Try: docker compose ps"
    )


def _run_migrations() -> None:
    from alembic.config import Config

    from alembic import command

    cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parent.parent / "alembic"))
    command.upgrade(cfg, "head")


async def _load_onet(path: str) -> int:
    from app.database import AsyncSessionLocal
    from app.engine.load import load_onet_if_empty

    snapshot = Path(path)
    if not snapshot.is_absolute():
        snapshot = Path(__file__).resolve().parent.parent / snapshot
    return await load_onet_if_empty(AsyncSessionLocal, snapshot)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s")
    from app.config import settings

    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1 :]
    if not args:
        raise SystemExit("Echelon: bootstrap needs a command, e.g. -- uvicorn app.main:app")

    asyncio.run(wait_for_db(settings.database_url))
    _run_migrations()
    # alembic's fileConfig() resets the root level and disables loggers that
    # already exist; restore ours so the lines below are visible.
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s", force=True)
    logger.disabled = False
    logger.info("migrations applied")
    asyncio.run(_load_onet(settings.onet_snapshot_path))
    sys.stdout.flush()
    os.execvp(args[0], args)


if __name__ == "__main__":
    main()
