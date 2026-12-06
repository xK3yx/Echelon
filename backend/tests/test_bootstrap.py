import pytest

from app.bootstrap import wait_for_db
from app.seed.seed import seed_if_empty


async def test_seed_if_empty_seeds_once(db_session_factory):
    first = await seed_if_empty(db_session_factory)
    second = await seed_if_empty(db_session_factory)
    assert first > 0
    assert second == 0


async def test_wait_for_db_gives_clear_message_when_unreachable():
    with pytest.raises(SystemExit) as exc:
        await wait_for_db("postgresql+asyncpg://x:x@127.0.0.1:1/x", attempts=2, delay_s=0)
    assert "cannot reach the database" in str(exc.value)
    assert "docker compose ps" in str(exc.value)
