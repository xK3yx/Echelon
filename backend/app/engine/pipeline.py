"""The recommendation pipeline. Code decides every career, tier and position; the LLM only
words the explanation, and only from the evidence."""

import asyncio
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.engine.evidence import build_evidence, build_learning_path
from app.engine.explain import explain
from app.engine.llm import LlmClient
from app.engine.normalise import normalise_skills
from app.engine.score import (
    OccupationVectors,
    assign_tiers,
    constellations,
    occupation_from_rows,
    place,
    profile_from_normalised,
    score_occupation,
)
from app.engine.steer import apply_steering
from app.models.onet import (
    OnetElement,
    OnetMeta,
    OnetOccupation,
    OnetOccupationElement,
    OnetOccupationWorkStyle,
    OnetTech,
    OnetWorkStyle,
)
from app.models.profile import Profile
from app.schemas.engine import (
    CareerResult,
    ComponentsRead,
    PathStep,
    ResultsV2,
    SteerAction,
)

_EXPLAIN_CONCURRENCY = 5


class NoOnetData(Exception):
    """The O*NET tables are empty."""


async def load_occupations(
    db: AsyncSession, codes: set[str] | None = None
) -> list[OccupationVectors]:
    """Occupations (all, or just `codes`) from the database, ordered by code."""
    occ_q = select(
        OnetOccupation.code,
        OnetOccupation.title,
        OnetOccupation.family,
        OnetOccupation.job_zone,
        OnetOccupation.interests,
    ).order_by(OnetOccupation.code)
    el_q = select(
        OnetOccupationElement.code,
        OnetOccupationElement.element_id,
        OnetOccupationElement.im,
        OnetOccupationElement.lv,
    )
    ws_q = select(
        OnetOccupationWorkStyle.code, OnetOccupationWorkStyle.style_id, OnetOccupationWorkStyle.im
    )
    tech_q = select(OnetTech.code, OnetTech.example)
    if codes is not None:
        occ_q = occ_q.where(OnetOccupation.code.in_(codes))
        el_q = el_q.where(OnetOccupationElement.code.in_(codes))
        ws_q = ws_q.where(OnetOccupationWorkStyle.code.in_(codes))
        tech_q = tech_q.where(OnetTech.code.in_(codes))

    elements: dict[str, list] = defaultdict(list)
    for code, element_id, im, lv in (await db.execute(el_q)).all():
        elements[code].append((element_id, im, lv))
    styles: dict[str, list] = defaultdict(list)
    for code, style_id, im in (await db.execute(ws_q)).all():
        styles[code].append((style_id, im))
    tech: dict[str, list] = defaultdict(list)
    for code, example in (await db.execute(tech_q)).all():
        tech[code].append(example)

    return [
        occupation_from_rows(
            code, title, family, job_zone, interests, elements[code], styles[code], tech[code]
        )
        for code, title, family, job_zone, interests in (await db.execute(occ_q)).all()
    ]


async def load_element_lookup(db: AsyncSession) -> dict[str, tuple[str, str]]:
    """Element and work-style id -> (name, kind); work styles have kind "work_style"."""
    lookup = {
        i: (name, kind)
        for i, name, kind in (
            await db.execute(select(OnetElement.id, OnetElement.name, OnetElement.kind))
        ).all()
    }
    for i, name in (await db.execute(select(OnetWorkStyle.id, OnetWorkStyle.name))).all():
        lookup[i] = (name, "work_style")
    return lookup


async def _explain_all(
    jobs: dict[str, tuple], all_titles: set[str], llm: LlmClient | None
) -> dict[str, tuple[str, str]]:
    sem = asyncio.Semaphore(_EXPLAIN_CONCURRENCY)

    async def one(code: str) -> tuple[str, tuple[str, str]]:
        evidence, title = jobs[code]
        async with sem:
            return code, await explain(evidence, title, all_titles, llm)

    return dict(await asyncio.gather(*(one(c) for c in jobs)))


async def run_pipeline(
    profile_row: Profile,
    db: AsyncSession,
    llm: LlmClient | None,
    steering: list[SteerAction],
    previous: ResultsV2 | None = None,
) -> ResultsV2:
    """Score every occupation, apply steering, tier, place, then add evidence, explanations
    and (strong tier only) learning paths.

    `previous` is the results being replaced. Explanations and paths are reused by career
    code, so a re-run after steering only explains careers that are new to the results.
    """
    occupations = await load_occupations(db)
    if not occupations:
        raise NoOnetData
    release = await db.scalar(select(OnetMeta.release).order_by(OnetMeta.loaded_at.desc()).limit(1))
    elements = await load_element_lookup(db)
    by_code = {o.code: o for o in occupations}
    all_titles = {o.title for o in occupations}

    normalised = await normalise_skills(list(profile_row.skills), db, llm)
    profile = profile_from_normalised(
        {k: float(v) for k, v in profile_row.riasec.items()},
        {k: float(v) for k, v in profile_row.work_styles.items()},
        normalised,
    )

    scored = [score_occupation(profile, o) for o in occupations]
    steered = apply_steering(scored, steering)
    results = place(assign_tiers(steered))

    evidence = {
        r.code: build_evidence(profile, by_code[r.code], normalised, elements=elements)
        for r in results
    }
    links = constellations(
        [r for r in results if not r.dismissed],
        {c: [t.element_id for t in ev.transferable] for c, ev in evidence.items()},
    )

    old = {c.code: c for c in previous.careers} if previous else {}
    fresh = {c: (evidence[c], by_code[c].title) for c in evidence if c not in old}
    explained = await _explain_all(fresh, all_titles, llm)

    careers: list[CareerResult] = []
    for r in results:
        prev = old.get(r.code)
        text, source = (prev.explanation, prev.explanation_source) if prev else explained[r.code]
        path: list[PathStep] | None = None
        if r.tier == "strong":
            path = (
                prev.path
                if prev is not None and prev.path is not None
                else await build_learning_path(by_code[r.code], evidence[r.code], db)
            )
        careers.append(
            CareerResult(
                code=r.code,
                title=by_code[r.code].title,
                family=r.family,
                tier=r.tier,
                fit=r.fit,
                components=ComponentsRead(
                    interest=r.components.interest,
                    skills=r.components.skills,
                    work_style=r.components.work_style,
                ),
                confidence=r.confidence,
                ring=r.ring,
                angle=r.angle,
                evidence=evidence[r.code],
                explanation=text,
                explanation_source=source,
                dismissed=r.dismissed,
                path=path,
            )
        )

    return ResultsV2(
        release=str(release or ""),
        careers=careers,
        constellations=links,
        unmatched_skills=[n.raw for n in normalised if not n.matched],
    )


def model_used(llm: LlmClient | None) -> str:
    return f"onet-engine+{settings.groq_model_extraction}" if llm is not None else "onet-engine"
