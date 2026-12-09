"""Evidence objects and the learning path. Code builds the evidence; nothing is shown
that is not in it. Time is shown only from real course durations."""

from collections.abc import Mapping
from typing import NamedTuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.normalise import NormalisedSkill
from app.engine.score import OccupationVectors, ScoringProfile
from app.schemas.engine import Evidence, Gap, PathStep, SkillMatch
from app.services.courses.aggregator import fetch_courses

# O*NET's own Job Zone titles.
JOB_ZONE_LABELS: dict[int, str] = {
    1: "Little or no preparation",
    2: "Some preparation",
    3: "Medium preparation",
    4: "Considerable preparation",
    5: "Extensive preparation",
}

GAP_IM_MIN = 3.5
MAX_GAPS = 6
MAX_PATH_STEPS = 5
STYLE_IM_MIN = 3.5
STYLE_MAX_DIFF = 0.75
_AREAS = "RIASEC"


def _top(values: Mapping[str, float], n: int) -> list[str]:
    """Top n RIASEC letters by value descending, then letter order."""
    return sorted(_AREAS, key=lambda a: (-values[a], _AREAS.index(a)))[:n]


def build_evidence(
    profile: ScoringProfile,
    occ: OccupationVectors,
    normalised: list[NormalisedSkill],
    *,
    elements: Mapping[str, tuple[str, str]],
) -> Evidence:
    """Evidence for one occupation.

    `elements` maps an O*NET element or work-style id to (name, kind). It is passed in
    (not queried) so this stays pure; work styles use kind "work_style".
    """
    # First normalised skill, in input order, that maps to each element.
    first_skill: dict[str, str] = {}
    for n in normalised:
        for element_id in n.element_ids:
            first_skill.setdefault(element_id, n.raw)

    transferable = sorted(
        (
            SkillMatch(
                user_skill=first_skill[i],
                element_id=i,
                element_name=elements[i][0],
                importance=im,
            )
            for i, (im, _lv) in occ.elements.items()
            if i in first_skill
        ),
        key=lambda m: (-m.importance, m.element_id),
    )

    gaps = [
        Gap(
            element_id=i,
            element_name=elements[i][0],
            kind=elements[i][1],
            importance=im,
            level_required=lv,
        )
        for i, (im, lv) in sorted(occ.elements.items(), key=lambda kv: (-kv[1][0], kv[0]))
        if im >= GAP_IM_MIN and i not in first_skill
    ][:MAX_GAPS]

    user_top = set(_top(profile.riasec, 3))
    interest_codes = [a for a in _top(occ.interests, 2) if a in user_top]

    styles_aligned = sorted(
        elements[i][0]
        for i, occ_im in occ.work_styles.items()
        if i in profile.work_styles
        and occ_im >= STYLE_IM_MIN
        and abs(profile.work_styles[i] - occ_im) <= STYLE_MAX_DIFF
    )

    return Evidence(
        transferable=transferable,
        interest_codes=interest_codes,
        styles_aligned=styles_aligned,
        gaps=gaps,
        job_zone=occ.job_zone,
        job_zone_label=JOB_ZONE_LABELS[occ.job_zone],
        # A degraded skill's match is unknown, so it is not listed as missing from O*NET.
        unmatched_skills=[n.raw for n in normalised if not n.matched and not n.degraded],
    )


class LearningPath(NamedTuple):
    steps: list[PathStep]
    # True when any step's courses are the ranker's unranked fallback. Such a path is
    # shown but not stored, so a later request builds it again.
    fell_back: bool


async def build_learning_path(
    occ: OccupationVectors, evidence: Evidence, db: AsyncSession | None
) -> LearningPath:
    """One step per gap (up to 5, importance descending). A link appears once on a path: the
    first gap that finds it keeps it. Minutes is the sum of the courses' real durations, and
    None unless every course has one."""
    steps: list[PathStep] = []
    fell_back = False
    seen: set[str] = set()
    for gap in evidence.gaps[:MAX_PATH_STEPS]:
        courses, step_fell_back = await fetch_courses(
            query_key=f"{occ.code}|{gap.element_id}",
            career_name=occ.title,
            gap_skills=[gap.element_name],
            db=db,
        )
        courses = [c for c in courses if c.url not in seen]
        seen.update(c.url for c in courses)
        durations = [c.duration_minutes for c in courses]
        minutes = (
            sum(d for d in durations if d is not None)
            if durations and all(d is not None for d in durations)
            else None
        )
        fell_back = fell_back or step_fell_back
        steps.append(PathStep(gap=gap, courses=courses, minutes=minutes))
    return LearningPath(steps, fell_back)
