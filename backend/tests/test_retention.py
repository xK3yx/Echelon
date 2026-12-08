"""Old profiles and results are deleted, so the free database stays small."""

import datetime as dt
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.jobs import purge_old
from app.models import ChatMessage, Profile, Recommendation

NOW = dt.datetime(2027, 1, 1, tzinfo=dt.UTC)


def _ago(days: int) -> dt.datetime:
    return NOW - dt.timedelta(days=days)


async def _profile(db: AsyncSession, days: int) -> uuid.UUID:
    row = Profile(
        id=uuid.uuid4(),
        skills=[],
        riasec={},
        work_styles={},
        education_level="bachelors",
        created_at=_ago(days),
    )
    db.add(row)
    await db.commit()
    return row.id


async def _result(db: AsyncSession, days: int, *, shared: bool = False) -> tuple:
    profile_id = await _profile(db, days)
    rec = Recommendation(
        id=uuid.uuid4(),
        profile_id=profile_id,
        result={},
        model_used="t",
        is_public=shared,
        share_id=str(uuid.uuid4()) if shared else None,
        created_at=_ago(days),
    )
    db.add(rec)
    await db.commit()
    db.add(ChatMessage(recommendation_id=rec.id, role="user", content="hi"))
    await db.commit()
    return profile_id, rec.id


async def _exists(db: AsyncSession, model, key) -> bool:
    return await db.scalar(select(model.id).where(model.id == key)) is not None


async def test_purge_boundaries(db: AsyncSession):
    kept = [await _result(db, 179), await _result(db, 364, shared=True)]
    gone = [await _result(db, 181), await _result(db, 366, shared=True)]
    lonely_old, lonely_new = await _profile(db, 181), await _profile(db, 179)

    await purge_old(db, NOW)

    for profile_id, rec_id in kept:
        assert await _exists(db, Recommendation, rec_id)
        assert await _exists(db, Profile, profile_id)
    for profile_id, rec_id in gone:
        assert not await _exists(db, Recommendation, rec_id)
        assert not await _exists(db, Profile, profile_id)
        chats = await db.scalar(
            select(ChatMessage.id).where(ChatMessage.recommendation_id == rec_id)
        )
        assert chats is None
    assert not await _exists(db, Profile, lonely_old)
    assert await _exists(db, Profile, lonely_new)


async def test_an_old_profile_with_a_recent_result_is_kept(db: AsyncSession):
    profile_id = await _profile(db, 400)
    db.add(
        Recommendation(
            id=uuid.uuid4(), profile_id=profile_id, result={}, model_used="t", created_at=_ago(1)
        )
    )
    await db.commit()
    await purge_old(db, NOW)
    assert await _exists(db, Profile, profile_id)
