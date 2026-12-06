from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.engine.evidence import JOB_ZONE_LABELS
from app.models.onet import OnetOccupation
from app.schemas.engine import OccupationRead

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
