"""A daily cap on requests that use the free AI and search quotas (Groq, YouTube, Tavily).

One unit is one request that would call them: a recommendation or steer, a chat message, a
resume parse, or a course search that misses the cache. The count lives in Postgres, so it
survives restarts, and starts again at UTC midnight.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.engine.llm import LlmClient, llm_or_none
from app.models.budget import AiBudget

USED_UP_MESSAGE = "Echelon's free AI allowance for today is used up. Try again tomorrow."


class BudgetSpent(Exception):
    """Today's allowance is used up."""


def _today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


async def try_spend(db: AsyncSession, n: int = 1) -> bool:
    """Take `n` units from today's allowance; False (and nothing taken) if it would exceed
    the cap. Commits, so call it before taking any row lock."""
    cap = settings.daily_ai_request_cap
    if n > cap:
        return False
    stmt = insert(AiBudget).values(day=_today(), count=n)
    stmt = stmt.on_conflict_do_update(
        index_elements=[AiBudget.day],
        set_={"count": AiBudget.count + n},
        where=AiBudget.count + n <= cap,
    ).returning(AiBudget.count)
    spent = (await db.execute(stmt)).scalar_one_or_none()
    await db.commit()
    return spent is not None


class SpentLlm:
    """Stands in for the model once the allowance is gone: every call fails, so the engine
    takes its existing fallbacks (template explanations, skills marked for a later retry)."""

    async def complete(self, *args, **kwargs) -> str:
        raise BudgetSpent


async def budgeted_llm(db: AsyncSession) -> LlmClient | None:
    """The model for one request: None without a key, `SpentLlm` over the cap."""
    llm = llm_or_none()
    if llm is None or await try_spend(db):
        return llm
    return SpentLlm()
