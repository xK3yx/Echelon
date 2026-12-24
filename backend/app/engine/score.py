"""Deterministic fit scoring, tiering and chart placement. Pure functions: no DB, no LLM."""

import math
from bisect import bisect_left
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from itertools import combinations
from typing import Literal

from app.engine import config
from app.engine.families import FAMILIES
from app.engine.normalise import NormalisedSkill

AREAS = "RIASEC"
Tier = Literal["strong", "stretch", "wildcard"]
Entry = Literal["interest", "skills"]
EntryReason = Literal["skills", "flat_interests"]
_TIER_ORDER: tuple[Tier, ...] = ("strong", "stretch", "wildcard")
_RING_BANDS: dict[str, tuple[float, float]] = {
    "strong": (0.0, 0.33),
    "stretch": (0.34, 0.66),
    "wildcard": (0.67, 1.0),
}
_SECTOR = 45.0
_MARGIN = 6.0
_ELEMENT_IM_MIN = 3.0
_TECH_TARGET = 5


@dataclass(frozen=True)
class ScoringProfile:
    riasec: dict[str, float]
    work_styles: dict[str, float]
    element_ids: frozenset[str]
    tech_examples: frozenset[str]  # lowercased
    total_skills: int
    matched_skills: int
    education_level: str | None = None


@dataclass(frozen=True)
class OccupationVectors:
    code: str
    title: str
    family: str
    job_zone: int
    interests: dict[str, float]
    elements: dict[str, tuple[float, float | None]]  # id -> (im, lv)
    work_styles: dict[str, float]
    tech_examples: frozenset[str]  # lowercased


@dataclass(frozen=True)
class Components:
    interest: float
    skills: float
    work_style: float


@dataclass
class Scored:
    code: str
    family: str
    fit: float
    components: Components
    tier: Tier | None
    confidence: float
    ring: float = 0.0
    angle: float = 0.0
    dismissed: bool = False
    strong_allowed: bool = True
    # Needs a much higher degree than the person holds (config.DEGREE_HEAVY).
    degree_heavy: bool = False
    # A career that passed a tier's rules but was cut by its cap: tier is None and this names
    # the list it is reachable from (Strong's overflow goes to "stretch").
    reserve: Tier | None = None
    # The profile says enough about skills for the skills-led door (see assign_tiers).
    skills_door: bool = False
    # The profile's interests are too even to rank anything by (config.SPARSE).
    flat_interests: bool = False
    # Set by assign_tiers: "skills" for a Stretch career that came in by that door.
    entry: Entry = "interest"
    # Why a "skills" entry opened: "flat_interests" when the interest floor was waived for it.
    entry_reason: EntryReason | None = None
    # The career's job zone is more than one below the user's education level.
    below_level: bool = False

    @property
    def demoted(self) -> bool:
        """Ranked after the rest: neutral interests do not say a far easier job is a good pick."""
        return self.below_level and self.entry_reason == "flat_interests"


def occupation_from_snapshot(o: dict) -> OccupationVectors:
    return OccupationVectors(
        code=o["code"],
        title=o["title"],
        family=o["family"],
        job_zone=o["job_zone"],
        interests=dict(o["interests"]),
        elements={e["id"]: (e["im"], e.get("lv")) for e in o["elements"]},
        work_styles={w["id"]: w["im"] for w in o["work_styles"]},
        tech_examples=frozenset(t["example"].lower() for t in o["tech"]),
    )


def occupation_from_rows(
    code: str,
    title: str,
    family: str,
    job_zone: int,
    interests: dict[str, float],
    elements: Iterable[tuple[str, float, float | None]],
    work_styles: Iterable[tuple[str, float]],
    tech_examples: Iterable[str],
) -> OccupationVectors:
    """The same shapes as `occupation_from_snapshot`, from database rows."""
    return OccupationVectors(
        code=code,
        title=title,
        family=family,
        job_zone=job_zone,
        interests=dict(interests),
        elements={i: (im, lv) for i, im, lv in elements},
        work_styles=dict(work_styles),
        tech_examples=frozenset(t.lower() for t in tech_examples),
    )


def profile_from_normalised(
    riasec: dict[str, float],
    work_styles: dict[str, float],
    normalised: list[NormalisedSkill],
    education_level: str | None = None,
) -> ScoringProfile:
    return ScoringProfile(
        riasec=dict(riasec),
        work_styles=dict(work_styles),
        element_ids=frozenset(i for n in normalised for i in n.element_ids),
        tech_examples=frozenset(t.lower() for n in normalised for t in n.tech_examples),
        total_skills=len(normalised),
        matched_skills=sum(1 for n in normalised if n.matched),
        education_level=education_level,
    )


def _r4(x: float) -> float:
    return round(x, 4)


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    return sxy / math.sqrt(sxx * syy)


def interest_component(user: Mapping[str, float], occ: Mapping[str, float]) -> float:
    """(pearson + 1) / 2 over R..C; 0.5 when either vector has no variance."""
    r = _pearson([user[a] for a in AREAS], [occ[a] for a in AREAS])
    if r is None:
        return 0.5
    return min(1.0, max(0.0, (r + 1) / 2))


def occupation_coverage(profile: ScoringProfile, occ: OccupationVectors) -> float:
    """Share of the occupation's important elements the person has (0.8) plus tech overlap (0.2)."""
    relevant = {i: im for i, (im, _lv) in occ.elements.items() if im >= _ELEMENT_IM_MIN}
    total = sum(relevant.values())
    coverage = (
        sum(im for i, im in relevant.items() if i in profile.element_ids) / total if total else 0.0
    )
    if not occ.tech_examples:
        return coverage
    shared = len(profile.tech_examples & occ.tech_examples)
    tech = min(1.0, shared / min(_TECH_TARGET, len(occ.tech_examples)))
    return 0.8 * coverage + 0.2 * tech


def user_relevance(profile: ScoringProfile, occ: OccupationVectors) -> float:
    """Share of what the person brings that the occupation rates as important (0-1)."""
    if not profile.element_ids:
        return 0.0
    total = 0.0
    for eid in profile.element_ids:
        im = occ.elements.get(eid, (0.0, None))[0]
        if im >= _ELEMENT_IM_MIN:
            total += (im - 1) / 4
    return total / len(profile.element_ids)


def skills_component(profile: ScoringProfile, occ: OccupationVectors) -> float:
    b = config.SKILLS_BLEND
    return (1 - b) * occupation_coverage(profile, occ) + b * user_relevance(profile, occ)


def flat_work_styles(user: Mapping[str, float]) -> bool:
    """Every work style rated the same, as the form starts them: that says nothing."""
    return len(set(user.values())) <= 1


def work_style_component(user: Mapping[str, float], occ: Mapping[str, float]) -> float:
    """1 minus the mean gap; 0.5 when the ratings say nothing. Measured against a flat 3,
    careers that ask little of anyone would come out on top."""
    shared = user.keys() & occ.keys()
    if not shared or flat_work_styles(user):
        return 0.5
    mean_gap = sum(abs(user[k] - occ[k]) for k in shared) / len(shared)
    return min(1.0, max(0.0, 1 - mean_gap / 4))


def score_occupation(profile: ScoringProfile, occ: OccupationVectors) -> Scored:
    comps = Components(
        interest=_r4(interest_component(profile.riasec, occ.interests)),
        skills=_r4(skills_component(profile, occ)),
        work_style=_r4(work_style_component(profile.work_styles, occ.work_styles)),
    )
    w = config.WEIGHTS
    fit = (
        w["interest"] * comps.interest
        + w["skills"] * comps.skills
        + w["work_style"] * comps.work_style
    )
    level = profile.education_level
    strong_allowed = level is None or occ.job_zone <= config.EDUCATION_MAX_ZONE[level]
    ratio = profile.matched_skills / max(1, profile.total_skills)
    return Scored(
        code=occ.code,
        family=occ.family,
        fit=_r4(fit),
        components=comps,
        tier=None,
        confidence=_r4(0.5 * ratio + 0.5),
        strong_allowed=strong_allowed,
        degree_heavy=level in config.DEGREE_HEAVY["levels"]
        and occ.job_zone >= config.DEGREE_HEAVY["job_zone"],
        below_level=_below_level(occ.job_zone, level),
        skills_door=profile.total_skills >= config.SPARSE["min_skills"]
        and bool(profile.element_ids),
        flat_interests=max(profile.riasec.values()) - min(profile.riasec.values())
        < config.SPARSE["min_interest_spread"],
    )


def _is_strong(c: Components) -> bool:
    t = config.STRONG
    return c.skills >= t["skills_min"] and c.interest >= t["interest_min"]


def education_gated(s: Scored) -> bool:
    """Passes every Strong rule except the education gate (so it is Stretch or in reserve)."""
    return not s.dismissed and not s.strong_allowed and _is_strong(s.components)


def _is_stretch(c: Components) -> bool:
    t = config.STRETCH
    return c.interest >= t["interest_min"] and c.skills >= t["skills_min"]


def _is_wildcard(c: Components) -> bool:
    t = config.WILDCARD
    return (
        c.interest >= t["interest_min"]
        and c.work_style >= t["work_style_min"]
        and c.skills <= t["skills_max"]
    )


def _below_level(job_zone: int, level: str | None) -> bool:
    """More than one job zone under the highest the education level reaches (config)."""
    return level is not None and job_zone < config.EDUCATION_MAX_ZONE[level] - 1


def _rank(rows: list[Scored]) -> list[Scored]:
    return sorted(rows, key=lambda r: (r.demoted, -r.fit, r.code))


def _with_entry(scored: list[Scored]) -> list[Scored]:
    """Mark the careers that miss the interest-led rules but are among the profile's best on
    skills. The percentile counts every scored occupation, dismissed ones too, so steering
    cannot move it; ties count as not below, so a flat field lets nothing through."""
    t = config.SKILLS_LED
    ranked = sorted(s.components.skills for s in scored)

    def entry(s: Scored) -> tuple[Entry, EntryReason | None]:
        c = s.components
        # Flat interests say nothing about direction, so they set no floor.
        floor = 0.0 if s.flat_interests else t["interest_min"]
        if not s.skills_door or c.skills <= 0 or c.interest < floor:
            return "interest", None
        if (_is_strong(c) and s.strong_allowed) or _is_stretch(c):
            return "interest", None
        below = bisect_left(ranked, c.skills) / len(ranked)
        if below < t["percentile"]:
            return "interest", None
        waived = s.flat_interests and c.interest < t["interest_min"]
        return "skills", "flat_interests" if waived else "skills"

    rows = []
    for s in scored:
        kind, reason = entry(s)
        rows.append(replace(s, entry=kind, entry_reason=reason))
    return rows


def _stretch_picks(
    led: list[Scored], interest: list[Scored], flat: bool
) -> tuple[list[Scored], list[Scored]]:
    """The skills-led and the interest-led careers that fill Stretch, from ranked lists."""
    cap = config.CAPS["stretch"]
    led_places = min(config.SKILLS_LED["reserved"], cap, len(led))
    if flat:
        led_places = max(led_places, min(cap - len(interest), len(led)))
    return led[:led_places], interest[: cap - led_places]


def assign_tiers(scored: list[Scored]) -> list[Scored]:
    """Shown careers (strong, stretch, wildcard; fit desc, code asc), then the stretch reserve,
    the wildcard reserve and the dismissed rows.

    A cap limits what is shown, never what is reachable: a career a cap cuts keeps its place in
    a reserve. Strong's overflow joins Stretch's, ranked with it by fit.

    Stretch holds up to SKILLS_LED["reserved"] places for skills-led careers; the places they
    do not use go to interest-led ones. With flat interests, skills-led careers may also take
    the places interest-led ones leave empty. Only STRETCH_MAX_DEGREE_HEAVY of its careers may
    need a much higher degree; the next best take the other places."""
    scored = _with_entry(scored)
    live = [s for s in scored if not s.dismissed]
    dismissed = sorted((s for s in scored if s.dismissed), key=lambda s: s.code)

    # First matching tier wins; a tier's cap cutting a career does not demote it.
    claimed: dict[str, list[Scored]] = {t: [] for t in _TIER_ORDER}
    skills_led: list[Scored] = []
    for s in live:
        c = s.components
        if s.entry == "skills":
            skills_led.append(s)
        elif _is_strong(c) and s.strong_allowed:
            claimed["strong"].append(s)
        elif _is_stretch(c):
            claimed["stretch"].append(s)
        elif _is_wildcard(c):
            claimed["wildcard"].append(s)

    caps = config.CAPS
    ranked_strong = _rank(claimed["strong"])
    ranked_stretch = _rank(claimed["stretch"])
    strong = ranked_strong[: caps["strong"]]
    ranked_led = _rank(skills_led)
    flat = any(s.flat_interests for s in scored)
    led, interest = _stretch_picks(ranked_led, ranked_stretch, flat)
    heavy = [s for s in _rank(led + interest) if s.degree_heavy]
    if len(heavy) > config.STRETCH_MAX_DEGREE_HEAVY:
        kept = {s.code for s in heavy[: config.STRETCH_MAX_DEGREE_HEAVY]}
        led, interest = _stretch_picks(
            [s for s in ranked_led if not s.degree_heavy or s.code in kept],
            [s for s in ranked_stretch if not s.degree_heavy or s.code in kept],
            flat,
        )
    stretch = _rank(led + interest)
    strong_families = {s.family for s in strong}
    ranked_wildcard = _rank([s for s in claimed["wildcard"] if s.family not in strong_families])
    wildcard = ranked_wildcard[: caps["wildcard"]]

    shown = {s.code for s in stretch}
    stretch_reserve = _rank(
        ranked_strong[caps["strong"] :]
        + [s for s in ranked_stretch + ranked_led if s.code not in shown]
    )
    wildcard_reserve = ranked_wildcard[caps["wildcard"] :]

    out: list[Scored] = []
    for tier, rows in (("strong", strong), ("stretch", stretch), ("wildcard", wildcard)):
        out.extend(replace(s, tier=tier) for s in rows)
    out.extend(replace(s, tier=None, reserve="stretch") for s in stretch_reserve)
    out.extend(replace(s, tier=None, reserve="wildcard") for s in wildcard_reserve)
    out.extend(replace(s, tier=None, reserve=None) for s in dismissed)
    return out


def place(results: list[Scored]) -> list[Scored]:
    """Set ring (by tier band and fit) and angle (by family sector and interest) on tiered rows."""
    placed: dict[str, Scored] = {}

    for tier in _TIER_ORDER:
        members = [r for r in results if r.tier == tier and not r.dismissed]
        if not members:
            continue
        lo, hi = _RING_BANDS[tier]
        fits = [m.fit for m in members]
        top, bottom = max(fits), min(fits)
        for m in members:
            frac = 0.0 if top == bottom else (top - m.fit) / (top - bottom)
            placed[m.code] = replace(m, ring=_r4(lo + (hi - lo) * frac))

    for i, family in enumerate(FAMILIES):
        members = sorted(
            (placed[c] for c in placed if placed[c].family == family),
            key=lambda r: (-r.components.interest, r.code),
        )
        if not members:
            continue
        start, end = i * _SECTOR + _MARGIN, (i + 1) * _SECTOR - _MARGIN
        n = len(members)
        for k, m in enumerate(members):
            angle = (start + end) / 2 if n == 1 else start + (end - start) * k / (n - 1)
            placed[m.code] = replace(m, angle=_r4(angle))

    return [placed.get(r.code, r) for r in results]


def constellations(
    results: Iterable[Scored], evidence_by_code: Mapping[str, Iterable[str]]
) -> list[tuple[str, str]]:
    """Pairs (a < b) of careers sharing at least CONSTELLATION_MIN_SHARED transferable elements."""
    evidence = {r.code: set(evidence_by_code.get(r.code, ())) for r in results}
    return sorted(
        (a, b)
        for a, b in combinations(sorted(evidence), 2)
        if len(evidence[a] & evidence[b]) >= config.CONSTELLATION_MIN_SHARED
    )


def run_engine(profile: ScoringProfile, occupations: list[OccupationVectors]) -> list[Scored]:
    return place(assign_tiers([score_occupation(profile, o) for o in occupations]))
