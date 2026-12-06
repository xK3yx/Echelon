import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.engine.interests import load_questionnaire, riasec_from_answers, riasec_from_direct
from app.models.career import Career
from app.models.onet import OnetWorkStyle
from app.models.profile import Profile
from app.models.user import User
from app.schemas.engine import ProfileV2, ProfileV2Read, QuestionnaireRead
from app.schemas.matches import MatchesResponse, ScoredCareerRead
from app.services.matching import NEUTRAL_PERSONALITY, CareerData, ProfileData, rank_careers

router = APIRouter(tags=["profiles"])


def _invalid(message: str) -> HTTPException:
    return HTTPException(status_code=422, detail=message)


async def _work_style_rows(db: AsyncSession) -> list[OnetWorkStyle]:
    rows = await db.execute(select(OnetWorkStyle).order_by(OnetWorkStyle.id))
    return list(rows.scalars().all())


@router.get("/profiles/questionnaire", response_model=QuestionnaireRead)
async def get_questionnaire(db: AsyncSession = Depends(get_db)) -> QuestionnaireRead:
    q = load_questionnaire()
    styles = await _work_style_rows(db)
    return QuestionnaireRead(
        source=q["source"],
        items=q["items"],
        work_styles=[{"id": w.id, "name": w.name} for w in styles],
    )


@router.post("/profiles", response_model=ProfileV2Read, status_code=201)
async def create_profile(
    body: ProfileV2,
    db: AsyncSession = Depends(get_db),
) -> Profile:
    style_ids = {w.id for w in await _work_style_rows(db)}
    if set(body.work_styles) != style_ids:
        raise _invalid("work_styles must cover exactly the O*NET work styles")

    if body.interest_answers is not None:
        items = load_questionnaire()["items"]
        if not items:
            raise _invalid("this questionnaire has no items; send riasec_direct instead")
        if set(body.interest_answers) != {i["id"] for i in items}:
            raise _invalid("interest_answers must answer exactly the questionnaire items")
        riasec = riasec_from_answers(body.interest_answers, items)
    else:
        riasec = riasec_from_direct(body.riasec_direct or {})

    user = User(id=uuid.uuid4())
    db.add(user)
    await db.flush()  # persist user before profile FK reference

    profile = Profile(
        id=uuid.uuid4(),
        user_id=user.id,
        skills=body.skills,
        riasec=riasec,
        interest_answers=body.interest_answers,
        work_styles=body.work_styles,
        education_level=body.education_level,
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.get("/profiles/{profile_id}", response_model=ProfileV2Read)
async def get_profile(
    profile_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> Profile:
    result = await db.execute(select(Profile).where(Profile.id == profile_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


# Temporary endpoint — replaced by POST /api/recommendations in Phase 4.
# Useful for verifying rule-based scores before wiring the LLM.
@router.get("/profiles/{profile_id}/matches", response_model=MatchesResponse)
async def get_profile_matches(
    profile_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> MatchesResponse:
    result = await db.execute(select(Profile).where(Profile.id == profile_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")

    careers_result = await db.execute(select(Career))
    careers = careers_result.scalars().all()

    profile_data: ProfileData = {
        "skills": profile.skills,
        "interests": profile.interests or [],
        "personality": profile.personality or NEUTRAL_PERSONALITY,
        "education_level": profile.education_level,
    }
    career_data: list[CareerData] = [
        {
            "id": str(c.id),
            "slug": c.slug,
            "name": c.name,
            "category": c.category,
            "description": c.description,
            "required_skills": c.required_skills,
            "optional_skills": c.optional_skills,
            "personality_fit": c.personality_fit,
            "difficulty": c.difficulty,
        }
        for c in careers
    ]

    scored = rank_careers(profile_data, career_data)
    return MatchesResponse(
        profile_id=profile_id,
        matches=[ScoredCareerRead(**vars(s)) for s in scored],
    )
