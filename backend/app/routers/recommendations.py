import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.engine.llm import llm_or_none
from app.engine.paths import (
    CareerNotInResults,
    NotPathReady,
    RecommendationNotFound,
    ensure_career_path,
    is_steerable,
    is_v2,
    load_recommendation,
)
from app.engine.pipeline import NoOnetData, build_index_card, model_used, run_pipeline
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


async def _get_rec(
    db: AsyncSession, recommendation_id: uuid.UUID, *, lock: bool = False
) -> Recommendation:
    try:
        return await load_recommendation(db, recommendation_id, lock=lock)
    except RecommendationNotFound:
        raise HTTPException(status_code=404, detail="Recommendation not found") from None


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
        if existing is not None and is_v2(existing):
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
    if not is_steerable(rec):
        raise HTTPException(status_code=409, detail="This recommendation cannot be steered")
    previous = ResultsV2.model_validate(rec.result)
    steerable = {c.code for c in previous.careers} | {e.code for e in previous.reserve_index}
    if body.code not in steerable:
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


@router.get("/recommendations/{recommendation_id}/careers/{code}", response_model=CareerResult)
@limiter.limit("120/hour")
async def get_career(
    request: Request,
    recommendation_id: uuid.UUID,
    code: str,
    db: AsyncSession = Depends(get_db),
) -> CareerResult:
    """One career's card: as stored, or for a reserve career past the "more" cards, built on
    demand (template explanation) and not stored."""
    rec = await _get_rec(db, recommendation_id)
    if not is_v2(rec):
        raise HTTPException(status_code=404, detail="Career not found in this recommendation")
    if not is_steerable(rec):
        raise HTTPException(status_code=409, detail="This recommendation cannot be read")
    results = ResultsV2.model_validate(rec.result)
    stored = next((c for c in results.careers if c.code == code), None)
    if stored is not None:
        return stored
    profile = await db.scalar(select(Profile).where(Profile.id == rec.profile_id))
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    steering = [SteerAction.model_validate(a) for a in rec.steering or []]
    card = await build_index_card(profile, db, results, code, steering)
    if card is None:
        raise HTTPException(status_code=404, detail="Career not found in this recommendation")
    return card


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
    try:
        return await ensure_career_path(db, recommendation_id, code)
    except RecommendationNotFound:
        raise HTTPException(status_code=404, detail="Recommendation not found") from None
    except CareerNotInResults:
        raise HTTPException(
            status_code=404, detail="Career not found in this recommendation"
        ) from None
    except NotPathReady:
        raise HTTPException(status_code=409, detail="This recommendation cannot be read") from None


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
    # The search index is owner-only (its cards come from an owner-scoped endpoint), so the
    # public page does not get it. The reserve cards stay.
    public = RecommendationPublic.model_validate(rec)
    if isinstance(public.result, dict):
        public.result = {k: v for k, v in public.result.items() if k != "reserve_index"}
    return public
