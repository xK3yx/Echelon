from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.engine.evidence import JOB_ZONE_LABELS
from app.engine.openings import openings_for
from app.engine.routes import UnknownCareer, build_routes
from app.models.onet import OnetOccupation
from app.schemas.engine import OccupationRead
from app.schemas.openings import Openings
from app.schemas.routes import Routes

router = APIRouter(tags=["careers"])


@router.get("/careers/{code}", response_model=OccupationRead)
async def get_career(code: str, db: AsyncSession = Depends(get_db)) -> OccupationRead:
    """One O*NET occupation, by its O*NET-SOC code (for example 15-2051.00)."""
    occ = await db.scalar(select(OnetOccupation).where(OnetOccupation.code == code))
    if occ is None:
        raise HTTPException(status_code=404, detail="Career not found")
    return OccupationRead(
        code=occ.code,
        title=occ.title,
        family=occ.family,
        description=occ.description,
        tasks=list(occ.tasks),
        job_zone=occ.job_zone,
        job_zone_label=JOB_ZONE_LABELS[occ.job_zone],
    )


@router.get("/careers/{code}/routes", response_model=Routes)
async def get_career_routes(code: str, db: AsyncSession = Depends(get_db)) -> Routes:
    """How people usually get into a career: education levels, fields of study, apprenticeships
    and training, from O*NET. Deterministic and cached; no model is involved."""
    try:
        return await build_routes(code, db)
    except UnknownCareer:
        raise HTTPException(status_code=404, detail="Career not found") from None


@router.get("/careers/{code}/openings", response_model=Openings)
async def get_career_openings(code: str, db: AsyncSession = Depends(get_db)) -> Openings:
    """Job sites for a career as plain links, with its first reported titles for searching.
    Nothing about the person is involved."""
    family = await db.scalar(select(OnetOccupation.family).where(OnetOccupation.code == code))
    if family is None:
        raise HTTPException(status_code=404, detail="Career not found")
    return await openings_for(code, family, db)
