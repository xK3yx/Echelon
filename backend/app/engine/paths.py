"""Learning paths on demand: build one career's path, store it in the recommendation's
result, and hand it back. Shared by the path endpoint and the PDF export."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.evidence import build_learning_path
from app.engine.pipeline import build_index_card, load_occupations
from app.models.profile import Profile
from app.models.recommendation import Recommendation
from app.schemas.engine import CareerResult, PathStep, ResultsV2, SteerAction


class RecommendationNotFound(Exception):
    pass


class CareerNotInResults(Exception):
    pass


class NotPathReady(Exception):
    """The result is v2 but predates stored skill normalisation, so it cannot be read."""


def is_v2(rec: Recommendation) -> bool:
    return isinstance(rec.result, dict) and rec.result.get("version") == 2


def is_steerable(rec: Recommendation) -> bool:
    """A v2 result that stored its skill normalisation (created by this pipeline)."""
    return is_v2(rec) and "normalised_skills" in rec.result


async def load_recommendation(
    db: AsyncSession, recommendation_id: uuid.UUID, *, lock: bool = False
) -> Recommendation:
    query = select(Recommendation).where(Recommendation.id == recommendation_id)
    if lock:
        # Row lock until commit: concurrent steers and path writes queue up. Hold it only
        # across a read-modify-write with no other commit in between (see ensure_career_path).
        query = query.with_for_update().execution_options(populate_existing=True)
    rec = (await db.execute(query)).scalar_one_or_none()
    if rec is None:
        raise RecommendationNotFound
    return rec


def _find(rec: Recommendation, code: str) -> tuple[ResultsV2, CareerResult]:
    if not is_v2(rec):
        raise CareerNotInResults
    if not is_steerable(rec):
        raise NotPathReady
    results = ResultsV2.model_validate(rec.result)
    career = next((c for c in results.careers if c.code == code), None)
    if career is None:
        raise CareerNotInResults
    return results, career


async def ensure_career_path(
    db: AsyncSession, recommendation_id: uuid.UUID, code: str
) -> list[PathStep]:
    """The learning path for one career. Built on first request, then stored in the result.

    The path is built with no row lock held: the course fetch can take many seconds and its
    cache commits would end any transaction (and lock) opened before it. Only then is the row
    locked and re-read, and that career's `path` alone set on the fresh result, so a steer that
    landed during the build is kept. If the fresh result no longer holds the career (a steer
    removed it), or any step's courses are an unranked fallback, the path is returned but not
    stored, and a later request builds it again.

    A career that is only in the result's `reserve_index` has no card to store a path on: its
    card is built on demand and the path is built from that card's gaps and returned, but never
    persisted (the stored result keeps its shape), so it is rebuilt if asked for again."""
    rec = await load_recommendation(db, recommendation_id)
    try:
        _, career = _find(rec, code)
    except CareerNotInResults:
        if not is_steerable(rec):
            raise
        return await _index_path(db, rec, code)
    if career.path is not None:
        return career.path

    occupations = await load_occupations(db, {code})
    if not occupations:
        raise CareerNotInResults
    built = await build_learning_path(occupations[0], career.evidence, db)
    if built.fell_back:
        return built.steps

    # Never write a `results` read before an await that can commit: re-read it under the lock.
    rec = await load_recommendation(db, recommendation_id, lock=True)
    try:
        results, fresh = _find(rec, code)
    except (CareerNotInResults, NotPathReady):
        await db.commit()
        return built.steps
    if fresh.path is not None:  # another request stored one first
        await db.commit()
        return fresh.path
    fresh.path = built.steps
    rec.result = results.model_dump(mode="json")  # a new object, so the JSONB change is seen
    await db.commit()
    return built.steps


async def _index_path(db: AsyncSession, rec: Recommendation, code: str) -> list[PathStep]:
    results = ResultsV2.model_validate(rec.result)
    profile = await db.scalar(select(Profile).where(Profile.id == rec.profile_id))
    if profile is None:
        raise CareerNotInResults
    steering = [SteerAction.model_validate(a) for a in rec.steering or []]
    card = await build_index_card(profile, db, results, code, steering)
    if card is None:
        raise CareerNotInResults
    occupations = await load_occupations(db, {code})
    return (await build_learning_path(occupations[0], card.evidence, db)).steps
