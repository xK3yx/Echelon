import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.engine.evidence import build_learning_path
from app.engine.llm import llm_or_none
from app.engine.pipeline import NoOnetData, load_occupations, model_used, run_pipeline
from app.limiter import limiter
from app.models.profile import Profile
from app.models.recommendation import Recommendation
from app.schemas.engine import CareerResult, PathStep, ResultsV2, SteerAction, SteerRequest
from app.schemas.recommendation import (
    RecommendationPublic,
    RecommendationRead,
    RecommendationRequest,
)

router = APIRouter(tags=["recommendations"])

# uvicorn configures this logger; app.* loggers are not shown by default.
logger = logging.getLogger("uvicorn.error")

_NO_DATA = "No O*NET data loaded. Start the backend so the snapshot loads first."


def _is_v2(rec: Recommendation) -> bool:
    return isinstance(rec.result, dict) and rec.result.get("version") == 2


def _is_steerable(rec: Recommendation) -> bool:
    """A v2 result that stored its skill normalisation (created by this pipeline)."""
    return _is_v2(rec) and "normalised_skills" in rec.result


async def _get_rec(
    db: AsyncSession, recommendation_id: uuid.UUID, *, lock: bool = False
) -> Recommendation:
    query = select(Recommendation).where(Recommendation.id == recommendation_id)
    if lock:
        # Row lock until commit: concurrent steers and path writes queue up, none is lost.
        query = query.with_for_update().execution_options(populate_existing=True)
    result = await db.execute(query)
    rec = result.scalar_one_or_none()
    if rec is None:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    return rec


@router.post("/recommendations", response_model=RecommendationRead, status_code=201)
@limiter.limit("20/hour")
async def create_recommendation(
    request: Request,
    body: RecommendationRequest,
    db: AsyncSession = Depends(get_db),
) -> Recommendation:
    # Return the latest v2 result unless the caller explicitly asks for a refresh.
    if not body.refresh:
        cached = await db.execute(
            select(Recommendation)
            .where(Recommendation.profile_id == body.profile_id)
            .order_by(Recommendation.created_at.desc())
            .limit(1)
        )
        existing = cached.scalar_one_or_none()
        if existing is not None and _is_v2(existing):
            return existing

    profile = await db.scalar(select(Profile).where(Profile.id == body.profile_id))
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")

    llm = llm_or_none()
    try:
        results = await run_pipeline(profile, db, llm, [])
    except NoOnetData:
        raise HTTPException(status_code=409, detail=_NO_DATA) from None

    rec = Recommendation(
        id=uuid.uuid4(),
        profile_id=body.profile_id,
        result=results.model_dump(mode="json"),
        steering=[],
        model_used=model_used(llm),
    )
    db.add(rec)
    await db.commit()
    await db.refresh(rec)
    return rec


@router.get("/recommendations/{recommendation_id}", response_model=RecommendationRead)
async def get_recommendation(
    recommendation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> Recommendation:
    result = await db.execute(select(Recommendation).where(Recommendation.id == recommendation_id))
    rec = result.scalar_one_or_none()
    if rec is None:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    return rec


@router.post("/recommendations/{recommendation_id}/steer", response_model=RecommendationRead)
@limiter.limit("60/hour")
async def steer_recommendation(
    request: Request,
    recommendation_id: uuid.UUID,
    body: SteerRequest,
    db: AsyncSession = Depends(get_db),
) -> Recommendation:
    """Record a steering action and replay every stored action over the engine's scores."""
    rec = await _get_rec(db, recommendation_id, lock=True)
    if not _is_steerable(rec):
        raise HTTPException(status_code=409, detail="This recommendation cannot be steered")
    previous = ResultsV2.model_validate(rec.result)
    if body.code not in {c.code for c in previous.careers}:
        raise HTTPException(status_code=422, detail="That career is not in these results")

    profile = await db.scalar(select(Profile).where(Profile.id == rec.profile_id))
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")

    actions = [SteerAction.model_validate(a) for a in rec.steering or []]
    actions.append(SteerAction(code=body.code, action=body.action, at=datetime.now(UTC)))

    llm = llm_or_none()
    try:
        results = await run_pipeline(profile, db, llm, actions, previous)
    except NoOnetData:
        raise HTTPException(status_code=409, detail=_NO_DATA) from None

    rec.steering = [a.model_dump(mode="json") for a in actions]
    rec.result = results.model_dump(mode="json")
    rec.model_used = model_used(llm)
    await db.commit()
    await db.refresh(rec)
    return rec


@router.get(
    "/recommendations/{recommendation_id}/careers/{code}/path",
    response_model=list[PathStep],
)
@limiter.limit("60/hour")
async def get_career_path(
    request: Request,
    recommendation_id: uuid.UUID,
    code: str,
    db: AsyncSession = Depends(get_db),
) -> list[PathStep]:
    """The learning path for one career. Built on first request, then stored in the result."""
    not_found = HTTPException(status_code=404, detail="Career not found in this recommendation")

    def find(rec: Recommendation) -> tuple[ResultsV2, CareerResult]:
        if not _is_v2(rec):
            raise not_found
        if not _is_steerable(rec):
            raise HTTPException(status_code=409, detail="This recommendation cannot be read")
        results = ResultsV2.model_validate(rec.result)
        career = next((c for c in results.careers if c.code == code), None)
        if career is None:
            raise not_found
        return results, career

    # A stored path is a plain read; the row is locked only when a path must be built.
    _, career = find(await _get_rec(db, recommendation_id))
    if career.path is not None:
        return career.path

    rec = await _get_rec(db, recommendation_id, lock=True)
    results, career = find(rec)
    if career.path is not None:  # another request built it while this one waited
        await db.commit()
        return career.path
    occupations = await load_occupations(db, {code})
    if not occupations:
        raise not_found
    path = await build_learning_path(occupations[0], career.evidence, db)
    career.path = path
    rec.result = results.model_dump(mode="json")  # a new object, so the JSONB change is seen
    await db.commit()
    return path


@router.post("/recommendations/{recommendation_id}/share", response_model=RecommendationRead)
async def share_recommendation(
    recommendation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> Recommendation:
    """Mark a recommendation as publicly shareable.  Idempotent."""
    result = await db.execute(select(Recommendation).where(Recommendation.id == recommendation_id))
    rec = result.scalar_one_or_none()
    if rec is None:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    rec.is_public = True
    await db.commit()
    await db.refresh(rec)
    return rec


@router.get("/recommendations/{recommendation_id}/public", response_model=RecommendationPublic)
async def get_public_recommendation(
    recommendation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> Recommendation:
    """Fetch a recommendation without auth — only works when is_public=True."""
    result = await db.execute(select(Recommendation).where(Recommendation.id == recommendation_id))
    rec = result.scalar_one_or_none()
    if rec is None or not rec.is_public:
        raise HTTPException(status_code=404, detail="Recommendation not found or not public")
    return rec
