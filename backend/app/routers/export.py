"""
GET /api/recommendations/{id}/pdf — render a career report as a PDF.

Uses WeasyPrint to render a Jinja2 HTML template: the star chart as a static plate (inline SVG,
app/services/report_chart.py), then each shown career's evidence, learning path and Routes in,
on a light paper ground in the screen's type (EB Garamond and Hanken Grotesk, embedded from
templates/fonts, so nothing is fetched at render time). Find openings is never in the report.

The recommendation must exist; no is_public check — the owner (who has the UUID) can download their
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
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.engine.openings import load_sites
from app.engine.paths import (
    CareerNotInResults,
    NotPathReady,
    RecommendationNotFound,
    ensure_career_path,
    is_v2,
)
from app.engine.routes import (
    APPRENTICESHIP_NOTE,
    LICENCE_NOTE,
    NO_EDUCATION_DATA,
    SOURCE_NOTE,
    UnknownCareer,
    build_routes,
    reason_line,
)
from app.engine.routes import FOOTER as ROUTES_FOOTER
from app.limiter import limiter
from app.models.recommendation import Recommendation
from app.schemas.engine import CareerResult, ResultsV2
from app.schemas.routes import Routes
from app.services import report_chart
from app.services.courses.schemas import Course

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
    ("strong", "Strong fit"),
    ("stretch", "Stretch"),
    ("wildcard", "Wildcard"),
)


_INTEREST_NAME = {
    "R": "Realistic",
    "I": "Investigative",
    "A": "Artistic",
    "S": "Social",
    "E": "Enterprising",
    "C": "Conventional",
}


def _duration(minutes: int) -> str:
    hours, mins = divmod(minutes, 60)
    if not hours:
        return f"{mins} min"
    return f"{hours} h {mins} min" if mins else f"{hours} h"


def _share(share: float) -> str:
    return "under 1%" if share < 1 else f"{round(share)}%"


def _years(a) -> str | None:
    if a is None or a.years_min is None or a.years_max is None:
        return None
    low, high = a.years_min, a.years_max
    figure = f"{low:g}" if low == high else f"{low:g}–{high:g}"
    return f"about {figure} years in US programmes"


_jinja_env.filters["duration"] = _duration
_jinja_env.filters["level"] = lambda v: f"{v:g}"
_jinja_env.filters["share"] = _share
_jinja_env.filters["interest"] = lambda codes: [
    _INTEREST_NAME[c] for c in codes if c in _INTEREST_NAME
]
_jinja_env.globals.update(routes_years=_years, reason_line=reason_line)


def _host(url: str) -> str:
    host = urlsplit(url).hostname or ""
    return host.removeprefix("www.")


# Find openings stays off paper: a learning-path course hosted on a job site (LinkedIn Learning
# sits on linkedin.com) is left out of the report, as is every raw URL.
_JOB_SITE_HOSTS = frozenset(_host(s.url) for s in load_sites())


def _on_job_site(course: Course) -> bool:
    host = _host(course.url)
    channel = course.channel.lower()
    return any(host == h or host.endswith("." + h) or h in channel for h in _JOB_SITE_HOSTS)


def _paper_path(career: CareerResult) -> list[dict]:
    steps = []
    for step in career.path or []:
        courses = [c for c in step.courses if not _on_job_site(c)]
        if courses:
            steps.append({"gap": step.gap, "courses": courses})
    return steps


def _shown(c: CareerResult) -> bool:
    return c.tier is not None and not c.dismissed and c.reserve is None


def render_report(
    results: ResultsV2,
    *,
    routes_by_code: dict[str, Routes],
    generated_at: str,
) -> str:
    """The report's HTML: the static chart, then the shown careers by tier with their Routes."""
    tiers = [
        {
            "label": label,
            "careers": sorted(
                (c for c in results.careers if c.tier == tier and _shown(c)),
                key=lambda c: (-c.fit, c.code),
            ),
        }
        for tier, label in _TIERS
    ]
    return _jinja_env.get_template("report.html").render(
        generated_at=generated_at,
        release=results.release,
        chart=report_chart.render_svg(results.careers, results.constellations),
        tiers=[t for t in tiers if t["careers"]],
        routes=routes_by_code,
        paths={c.code: _paper_path(c) for c in results.careers if _shown(c)},
        unmatched_skills=results.unmatched_skills,
        attribution=ATTRIBUTION,
        footer=ROUTES_FOOTER,
        no_education=NO_EDUCATION_DATA,
        apprenticeship_note=APPRENTICESHIP_NOTE,
        licence_note=LICENCE_NOTE,
        source_note=SOURCE_NOTE,
    )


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

    routes_by_code: dict[str, Routes] = {}
    for career in results.careers:
        if _shown(career):
            try:
                routes_by_code[career.code] = await build_routes(career.code, db)
            except UnknownCareer:
                logger.warning("no routes for %s: not in the loaded O*NET data", career.code)

    html = render_report(
        results,
        routes_by_code=routes_by_code,
        generated_at=datetime.now(UTC).strftime("%-d %B %Y"),
    )

    # WeasyPrint's write_pdf() is synchronous and CPU-bound — offload it so
    # we don't block the event loop while rendering large reports.
    pdf_bytes = await asyncio.to_thread(
        wp.HTML(string=html, base_url=str(_TEMPLATES_DIR)).write_pdf
    )

    short_id = str(recommendation_id)[:8]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="echelon-report-{short_id}.pdf"'},
    )
