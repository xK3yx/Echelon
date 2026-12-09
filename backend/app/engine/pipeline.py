"""The recommendation pipeline. Code decides every career, tier and position; the LLM only
words the explanation, and only from the evidence."""

import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.engine import config
from app.engine.evidence import build_evidence
from app.engine.explain import explain, template_explanation
from app.engine.hints import profile_hints
from app.engine.llm import LlmClient
from app.engine.normalise import NormalisedSkill, normalise_skills
from app.engine.routes import (
    EDUCATION_LEVEL_WORDS,
    build_routes,
    needed_phrase,
)
from app.engine.score import (
    OccupationVectors,
    assign_tiers,
    constellations,
    education_gated,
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
    Evidence,
    NormalisedSkillRead,
    ReserveEntry,
    ResultsV2,
    RoutesReason,
    SteerAction,
)

_EXPLAIN_CONCURRENCY = 5

logger = logging.getLogger("echelon.engine.pipeline")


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


async def _routes_reason(
    db: AsyncSession, code: str, job_zone: int, education_level: str | None
) -> RoutesReason:
    """Why a gated career's Routes open: its most common level above the person's own (or, with
    none, the education its job zone usually needs) against the person's education in words."""
    routes = await build_routes(code, db)
    return RoutesReason(
        needed_bucket=needed_phrase(routes.distribution, education_level, job_zone),
        your_level=EDUCATION_LEVEL_WORDS.get(education_level or "", education_level or ""),
    )


def _evidence_for(evidence: Evidence, entry_reason: str | None) -> Evidence:
    """A career picked while the profile's interests were neutral says nothing about interests:
    leaving them out of its evidence keeps them off its card and out of its explanation."""
    if entry_reason == "flat_interests":
        return evidence.model_copy(update={"interest_codes": []})
    return evidence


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
    """Score every occupation, apply steering, tier, place, then add evidence and explanations.

    Learning paths are not built here (they are slow); the path endpoint builds them on
    demand. `previous` is the results being replaced: with it, the stored normalisation is
    reused (the LLM is never asked again), and explanations and already-built paths are
    reused by career code, so a re-run only explains careers that are new to the results.
    """
    t0 = time.perf_counter()
    occupations = await load_occupations(db)
    if not occupations:
        raise NoOnetData
    release = await db.scalar(select(OnetMeta.release).order_by(OnetMeta.loaded_at.desc()).limit(1))
    elements = await load_element_lookup(db)
    by_code = {o.code: o for o in occupations}
    all_titles = {o.title for o in occupations}
    t_load = time.perf_counter()

    if previous is not None:
        normalised = [NormalisedSkill(**n.model_dump()) for n in previous.normalised_skills]
    else:
        normalised = await normalise_skills(list(profile_row.skills), db, llm)
    t_norm = time.perf_counter()

    profile = profile_from_normalised(
        {k: float(v) for k, v in profile_row.riasec.items()},
        {k: float(v) for k, v in profile_row.work_styles.items()},
        normalised,
        education_level=profile_row.education_level,
    )
    scored = [score_occupation(profile, o) for o in occupations]
    steered = apply_steering(scored, steering)
    results = place(assign_tiers(steered))
    # The first MORE_LIMIT careers of each reserve get cards; the rest are listed in the index.
    seen: dict[str, int] = defaultdict(int)
    index_rows = []
    for r in results:
        if r.reserve:
            seen[r.reserve] += 1
            if seen[r.reserve] > config.MORE_LIMIT:
                index_rows.append(r)
    index_codes = {r.code for r in index_rows}
    results = [r for r in results if r.code not in index_codes]
    t_score = time.perf_counter()

    evidence = {
        r.code: _evidence_for(
            build_evidence(profile, by_code[r.code], normalised, elements=elements), r.entry_reason
        )
        for r in results
    }
    links = constellations(
        [r for r in results if r.tier],
        {c: [t.element_id for t in ev.transferable] for c, ev in evidence.items()},
    )
    t_evidence = time.perf_counter()

    old = {c.code: c for c in previous.careers} if previous else {}

    def was_shown(code: str) -> bool:
        """The previous results held a shown card for `code`. A dismissed row stores no tier
        and no reserve, so it counts as shown only if the model worded it (a dismissed
        reserve row has template text)."""
        prev = old.get(code)
        if prev is None:
            return False
        return prev.tier is not None or (prev.dismissed and prev.explanation_source == "llm")

    # The model words a shown career only when no shown card exists to reuse: one promoted out
    # of a reserve was worded by the template and now earns the model. Reserve and dismissed
    # rows never reach the model.
    fresh = {
        r.code: (evidence[r.code], by_code[r.code].title)
        for r in results
        if r.tier and not was_shown(r.code)
    }
    explained = await _explain_all(fresh, all_titles, llm)
    t_explain = time.perf_counter()
    logger.info(
        "pipeline timing | load=%.0fms normalise=%.0fms score=%.0fms evidence=%.0fms "
        "explain=%.0fms (%d new)",
        (t_load - t0) * 1000,
        (t_norm - t_load) * 1000,
        (t_score - t_norm) * 1000,
        (t_evidence - t_score) * 1000,
        (t_explain - t_evidence) * 1000,
        len(fresh),
    )

    careers: list[CareerResult] = []
    for r in results:
        prev = old.get(r.code)
        if r.code in explained:
            text, source = explained[r.code]
        elif prev is not None and (r.dismissed or (r.tier and was_shown(r.code))):
            text, source = prev.explanation, prev.explanation_source
        else:  # a reserve or never-seen dismissed row: a template from the evidence
            text, source = template_explanation(evidence[r.code], by_code[r.code].title), "template"
        gated = education_gated(r)
        careers.append(
            CareerResult(
                code=r.code,
                title=by_code[r.code].title,
                family=r.family,
                tier=r.tier,
                reserve=r.reserve,
                entry=r.entry,
                entry_reason=r.entry_reason,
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
                path=prev.path if prev else None,
                routes_open=gated,
                routes_reason=(
                    await _routes_reason(
                        db, r.code, by_code[r.code].job_zone, profile_row.education_level
                    )
                    if gated
                    else None
                ),
            )
        )

    return ResultsV2(
        release=str(release or ""),
        careers=careers,
        constellations=links,
        unmatched_skills=[n.raw for n in normalised if not n.matched and not n.degraded],
        normalised_skills=[
            NormalisedSkillRead(
                raw=n.raw,
                element_ids=n.element_ids,
                tech_examples=n.tech_examples,
                matched=n.matched,
                degraded=n.degraded,
                unsure=n.unsure,
            )
            for n in normalised
        ],
        normalisation_degraded=any(n.degraded for n in normalised),
        profile_hints=profile_hints(profile.riasec, profile.total_skills),
        reserve_index=[
            ReserveEntry(
                code=r.code,
                title=by_code[r.code].title,
                family=r.family,
                reserve=r.reserve,
                entry=r.entry,
                entry_reason=r.entry_reason,
            )
            for r in index_rows
        ],
    )


async def build_index_card(
    profile_row: Profile,
    db: AsyncSession,
    results: ResultsV2,
    code: str,
    steering: list[SteerAction],
) -> CareerResult | None:
    """The card for a career that is only in `results.reserve_index`, or None if it is not.

    Built from the stored skill normalisation and the profile with the same scoring and the
    same steering replay as the pipeline, so its fit matches the ranking. The explanation is the
    template, never the model. The card is not stored."""
    entry = next((e for e in results.reserve_index if e.code == code), None)
    if entry is None:
        return None
    occupations = await load_occupations(db, {code})
    if not occupations:
        return None
    occ = occupations[0]
    normalised = [NormalisedSkill(**n.model_dump()) for n in results.normalised_skills]
    profile = profile_from_normalised(
        {k: float(v) for k, v in profile_row.riasec.items()},
        {k: float(v) for k, v in profile_row.work_styles.items()},
        normalised,
        education_level=profile_row.education_level,
    )
    scored = score_occupation(profile, occ)
    # Steering scales whole families, so replay it over the career and a stub for every
    # steered code (its family is all that matters there).
    families = {c.code: c.family for c in results.careers}
    families.update({e.code: e.family for e in results.reserve_index})
    stubs = [
        replace(scored, code=a.code, family=families[a.code])
        for a in steering
        if a.code in families and a.code != code
    ]
    row = next(r for r in apply_steering([scored, *stubs], steering) if r.code == code)
    evidence = _evidence_for(
        build_evidence(profile, occ, normalised, elements=await load_element_lookup(db)),
        entry.entry_reason,
    )
    gated = education_gated(scored)
    return CareerResult(
        code=code,
        title=occ.title,
        family=occ.family,
        tier=None,
        reserve=entry.reserve,
        entry=entry.entry,
        entry_reason=entry.entry_reason,
        fit=row.fit,
        components=ComponentsRead(
            interest=row.components.interest,
            skills=row.components.skills,
            work_style=row.components.work_style,
        ),
        confidence=row.confidence,
        ring=0.0,
        angle=0.0,
        evidence=evidence,
        explanation=template_explanation(evidence, occ.title),
        explanation_source="template",
        dismissed=False,
        routes_open=gated,
        routes_reason=(
            await _routes_reason(db, code, occ.job_zone, profile_row.education_level)
            if gated
            else None
        ),
    )


def model_used(llm: LlmClient | None) -> str:
    return f"onet-engine+{settings.groq_model_extraction}" if llm is not None else "onet-engine"
