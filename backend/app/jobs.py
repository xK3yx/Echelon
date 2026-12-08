"""Background upkeep: delete old data so a small free database does not fill up."""

from __future__ import annotations

import asyncio
import datetime as dt
import logging

from sqlalchemy import delete, exists
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.profile import Profile
from app.models.recommendation import Recommendation

logger = logging.getLogger("uvicorn.error")

KEEP_DAYS = 180
KEEP_SHARED_DAYS = 365
_EVERY_S = 24 * 60 * 60


async def purge_old(db: AsyncSession, now: dt.datetime) -> None:
    """Delete results older than 180 days (shared ones: 365), then profiles older than 180
    days that no result uses. Chat messages go with their result (ON DELETE CASCADE)."""
    cutoff = now - dt.timedelta(days=KEEP_DAYS)
    shared_cutoff = now - dt.timedelta(days=KEEP_SHARED_DAYS)
    await db.execute(
        delete(Recommendation).where(
            Recommendation.share_id.is_(None), Recommendation.created_at < cutoff
        )
    )
    await db.execute(
        delete(Recommendation).where(
            Recommendation.share_id.is_not(None), Recommendation.created_at < shared_cutoff
        )
    )
    await db.execute(
        delete(Profile).where(
            Profile.created_at < cutoff,
            ~exists().where(Recommendation.profile_id == Profile.id),
        )
    )
    await db.commit()


async def retention_loop() -> None:
    """Purge at start-up and then daily. A failure is logged and tried again next time."""
    while True:
        try:
            async with AsyncSessionLocal() as db:
                await purge_old(db, dt.datetime.now(dt.UTC))
        except Exception:
            logger.warning("retention: purge failed", exc_info=True)
        await asyncio.sleep(_EVERY_S)
