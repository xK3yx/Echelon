"""
GET /api/recommendations/{id}/pdf — render a career report as a PDF.

Uses WeasyPrint to render a Jinja2 HTML template.  The recommendation must
exist; no is_public check — the owner (who has the UUID) can download their
own report.

WeasyPrint requires libcairo + libpango on the host (installed in the
production Dockerfile).  It is imported on the first PDF request, not at
startup, so the API boots without loading Cairo/Pango.  If the import fails
the endpoint returns 503 and the rest of the API keeps working.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import pathlib
import uuid
from datetime import UTC, datetime
from types import ModuleType

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.engine.paths import (
    CareerNotInResults,
    NotPathReady,
    RecommendationNotFound,
    ensure_career_path,
    is_v2,
)
from app.limiter import limiter
from app.models.recommendation import Recommendation
from app.schemas.engine import ResultsV2

logger = logging.getLogger(__name__)

router = APIRouter(tags=["export"])

_TEMPLATES_DIR = pathlib.Path(__file__).parent.parent.parent / "templates"
_jinja_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATES_DIR)),
    autoescape=select_autoescape(["html"]),
)

ATTRIBUTION = (
    "Includes information from O*NET (onetcenter.org) by the U.S. Department of Labor, "
    "Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license."
)

_TIERS = (
    ("strong", "Strong matches"),
    ("stretch", "Stretch options"),
    ("wildcard", "Wildcards"),
)


def _duration(minutes: int) -> str:
    hours, mins = divmod(minutes, 60)
    if not hours:
        return f"{mins} min"
    return f"{hours} h {mins} min" if mins else f"{hours} h"


_jinja_env.filters["duration"] = _duration
_jinja_env.filters["level"] = lambda v: f"{v:g}"


@functools.cache
def _load_weasyprint() -> ModuleType | None:
    """Import WeasyPrint once, on first use; None if its system libs are missing."""
    try:
        import weasyprint
    except Exception as exc:  # pragma: no cover
        logger.warning("weasyprint not available — PDF export will return 503: %s", exc)
        return None
    return weasyprint


@router.get("/recommendations/{recommendation_id}/pdf")
@limiter.limit("30/hour")
async def export_pdf(
    request: Request,
    recommendation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> Response:
    wp = _load_weasyprint()
    if wp is None:
        raise HTTPException(
            status_code=503,
            detail="PDF export is not available in this environment.",
        )

    rec = (
        await db.execute(select(Recommendation).where(Recommendation.id == recommendation_id))
    ).scalar_one_or_none()
    if rec is None:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    if not is_v2(rec):
        raise HTTPException(
            status_code=409,
            detail="This recommendation was made by an earlier version and has no report.",
        )

    results = ResultsV2.model_validate(rec.result)
    # Strong careers get their learning path built now if nobody has asked for it yet.
    # A failure to build one only leaves that path out of the report.
    for career in results.careers:
        if career.tier == "strong" and not career.dismissed and career.path is None:
            try:
                await ensure_career_path(db, recommendation_id, career.code)
            except (CareerNotInResults, NotPathReady, RecommendationNotFound):
                break
            except Exception:
                logger.exception("could not build the path for %s", career.code)
                await db.rollback()
    await db.refresh(rec)
    results = ResultsV2.model_validate(rec.result)

    tiers = [
        {
            "label": label,
            "careers": sorted(
                (c for c in results.careers if c.tier == tier and not c.dismissed),
                key=lambda c: (-c.fit, c.code),
            ),
        }
        for tier, label in _TIERS
    ]

    template = _jinja_env.get_template("report.html")
    html = template.render(
        generated_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        release=results.release,
        tiers=[t for t in tiers if t["careers"]],
        unmatched_skills=results.unmatched_skills,
        attribution=ATTRIBUTION,
    )

    # WeasyPrint's write_pdf() is synchronous and CPU-bound — offload it so
    # we don't block the event loop while rendering large reports.
    pdf_bytes = await asyncio.to_thread(wp.HTML(string=html).write_pdf)

    short_id = str(recommendation_id)[:8]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="echelon-report-{short_id}.pdf"'},
    )
