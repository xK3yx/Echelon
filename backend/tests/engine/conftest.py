from pathlib import Path

import pytest

from app.engine import normalise
from app.engine.load import load_onet_if_empty

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "onet_small.json.gz"


@pytest.fixture
async def db_with_fixture(session_factory):
    """An AsyncSession over the test database loaded with the 30-occupation fixture."""
    normalise.reset_cache()
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as session:
        yield session
    normalise.reset_cache()
