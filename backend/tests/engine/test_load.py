from pathlib import Path

from sqlalchemy import func, select

from app.engine.load import load_onet_if_empty
from app.models.onet import (
    OnetElement,
    OnetMeta,
    OnetOccupation,
    OnetOccupationElement,
    OnetOccupationWorkStyle,
    OnetTech,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "onet_small.json.gz"


async def test_load_onet_is_idempotent(session_factory):
    n1 = await load_onet_if_empty(session_factory, FIXTURE)
    n2 = await load_onet_if_empty(session_factory, FIXTURE)
    assert n1 == 30 and n2 == 0
    async with session_factory() as s:
        assert await s.scalar(select(func.count()).select_from(OnetOccupation)) == 30


async def test_loaded_occupation_has_vectors(session_factory):
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as s:
        occ = await s.get(OnetOccupation, "15-2051.00")
        assert occ.family == "Computing and maths" and occ.job_zone in range(1, 6)
        assert set(occ.interests) == {"R", "I", "A", "S", "E", "C"}
        assert occ.tasks
        els = (
            (
                await s.execute(
                    select(OnetOccupationElement).where(OnetOccupationElement.code == occ.code)
                )
            )
            .scalars()
            .all()
        )
        assert els and all(e.im >= 2.5 for e in els)
        assert await s.scalar(select(func.count()).select_from(OnetElement)) > 0
        assert await s.scalar(select(func.count()).select_from(OnetOccupationWorkStyle)) > 0
        assert await s.scalar(select(func.count()).select_from(OnetTech)) > 0


async def test_meta_row_records_the_snapshot_release(session_factory):
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as s:
        meta = (await s.execute(select(OnetMeta))).scalars().all()
    assert len(meta) == 1 and meta[0].release == "31.0" and meta[0].loaded_at is not None
