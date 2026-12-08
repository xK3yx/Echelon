"""Routes in: the usual education levels, a ladder of steps, apprenticeships and training.

Everything here comes from the loaded O*NET data (education RL, training RW/PT/OJ, the CIP and
RAPIDS crosswalks) or from the fixed sentences below. Nothing is invented: the training wording
only rephrases O*NET's own category text.
"""

import re
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.onet import (
    CipProgram,
    OnetApprenticeship,
    OnetCip,
    OnetEducation,
    OnetOccupation,
    OnetTraining,
)
from app.schemas.engine import RoutesReason
from app.schemas.routes import (
    Apprenticeship,
    LadderStep,
    Level,
    Routes,
    Specialisation,
    Training,
)

SOURCE_NOTE = "O*NET, US data"
FOUNDATION_STEP = "Foundation / pre-university (or equivalent school-leaving qualifications)"
FOUNDATION_NOTE = "The usual entry to a bachelor's outside the US."
RESEARCH_NOTE = "Research experience"
LICENCE_NOTE = (
    "Many countries require a licence or certificate for this work. "
    "Check the rules where you'll work."
)
APPRENTICESHIP_NOTE = (
    "Apprenticeships exist in most countries under local names "
    "(for example vocational or TVET programmes)."
)
NO_EDUCATION_DATA = "No education data for this career in O*NET."
FIELDS_ONLY_LABEL = "Fields of study that lead here"
FOOTER = "Based on US data (O*NET). Degree names and routes differ by country."

# O*NET Required Level of Education (RL) category -> display bucket (addendum table).
BUCKETS: dict[int, str] = {
    1: "Secondary school",
    2: "Secondary school",
    3: "Vocational certificate / diploma",
    4: "Diploma / associate degree",
    5: "Diploma / associate degree",
    6: "Bachelor's",
    7: "Graduate certificate",
    8: "Master's",
    9: "Post-master's certificate",
    10: "Professional degree (e.g. law or medicine; names differ by country)",
    11: "PhD / doctorate",
    12: "Postdoctoral research",
}
BUCKET_ORDER: list[str] = list(dict.fromkeys(BUCKETS.values()))
_BACHELORS = BUCKETS[6]
_MASTERS = BUCKETS[8]
_PHD = BUCKETS[11]
_FIELD_BUCKETS = {_BACHELORS, _MASTERS, _PHD}

# A career's job zone as the education it usually needs, for the gate reason when O*NET has no
# RL data for it. From O*NET's Job Zone education descriptions (zone 1: some need a high school
# diploma or GED; 2: usually a high school diploma; 3: vocational school, on-the-job experience or
# an associate's degree; 4: most need a four-year bachelor's degree; 5: most need graduate school).
# Each phrase carries its own article, to follow "This usually needs ...".
JOB_ZONE_EDUCATION: dict[int, str] = {
    1: "a high school diploma or GED certificate",
    2: "a high school diploma",
    3: "a vocational school certificate or an associate degree",
    4: "a bachelor's degree",
    5: "a graduate degree",
}

# Every RL display bucket as a phrase that follows "This usually needs ...", article included.
BUCKET_PHRASES: dict[str, str] = {
    BUCKETS[1]: "a secondary school diploma",
    BUCKETS[3]: "a vocational certificate or diploma",
    BUCKETS[4]: "an associate degree",
    BUCKETS[6]: "a bachelor's degree",
    BUCKETS[7]: "a graduate certificate",
    BUCKETS[8]: "a master's degree",
    BUCKETS[9]: "a post-master's certificate",
    BUCKETS[10]: "a professional degree",
    BUCKETS[11]: "a PhD or doctorate",
    BUCKETS[12]: "postdoctoral research",
}


# The person's education level as the display bucket it sits at, to rank O*NET's levels against.
_OWN_BUCKET = {
    "high_school": BUCKETS[1],
    "diploma": BUCKETS[4],
    "bachelors": BUCKETS[6],
    "masters": BUCKETS[8],
    "phd": BUCKETS[11],
}


def needed_phrase(distribution: list[Level], education_level: str | None, job_zone: int) -> str:
    """The level named in the gate sentence (R30): the most common RL level ranked above the
    person's own, preferring levels with a share of at least 10%; with none above theirs, the
    education the job zone usually needs. Never the person's own level."""
    own = _OWN_BUCKET.get(education_level or "")
    floor = BUCKET_ORDER.index(own) if own else -1
    above = [lv for lv in distribution if BUCKET_ORDER.index(lv.bucket) > floor]
    if not above:
        return JOB_ZONE_EDUCATION[job_zone]
    common = [lv for lv in above if lv.share >= _MIN_SHARE] or above
    best = min(common, key=lambda lv: (-lv.share, BUCKET_ORDER.index(lv.bucket)))
    return BUCKET_PHRASES[best.bucket]


def reason_line(reason: RoutesReason) -> str:
    """The gate tie-in line (R11). Mirrors frontend/src/lib/routes.ts `reasonLine`."""
    return f"This usually needs {reason.needed_bucket}; you've told us {reason.your_level}."


# Your education level, in plain words, for "you've told us ...".
EDUCATION_LEVEL_WORDS = {
    "high_school": "high school",
    "diploma": "a diploma",
    "bachelors": "a bachelor's degree",
    "masters": "a master's degree",
    "phd": "a PhD",
}

# O*NET's own category text, rephrased plainly. No duration appears that the category text
# does not give.
# RW (related work experience), 11 categories: None; up to 1 month; over 1 month up to 3
# months; ... over 10 years.
RW_WORDS: dict[int, str] = {
    1: "none",
    2: "up to 1 month",
    3: "1–3 months",
    4: "3–6 months",
    5: "6 months to 1 year",
    6: "1–2 years",
    7: "2–4 years",
    8: "4–6 years",
    9: "6–8 years",
    10: "8–10 years",
    11: "over 10 years",
}
# PT (on-site training), 9 categories: None; up to 1 month; over 1 month up to 3 months; ...
# over 4 years up to 10 years; over 10 years.
PT_WORDS: dict[int, str] = {
    1: "none",
    2: "up to 1 month",
    3: "over 1 month, up to 3 months",
    4: "over 3 months, up to 6 months",
    5: "over 6 months, up to 1 year",
    6: "over 1 year, up to 2 years",
    7: "over 2 years, up to 4 years",
    8: "over 4 years, up to 10 years",
    9: "over 10 years",
}
# OJ (on-the-job training), 9 categories: none or a short demonstration; beyond that up to 1
# month; then as PT.
OJ_WORDS: dict[int, str] = PT_WORDS | {
    1: "none, or a short demonstration",
    2: "beyond a short demonstration, up to 1 month",
}

_HEADLINE_MAX = 2
_MIN_SHARE = 10.0
_MAX_FIELDS = 6
_MAX_APPRENTICESHIP_TITLES = 3
_HOURS_PER_YEAR = 2000
_RESEARCH_RW_MIN = 8  # RW "Over 4 years, up to and including 6 years" or longer
_TRADES = "Trades, services and technical"
_ENGINEERING_SCIENCE = "Engineering and science"


class UnknownCareer(LookupError):
    """No occupation has this O*NET-SOC code."""


def _modal(dist: dict[int, float]) -> int | None:
    """The category with the highest share; the lower category on a tie."""
    return min(dist, key=lambda c: (-dist[c], c)) if dist else None


def apprenticeship_years(hours: list[int | None]) -> tuple[float | None, float | None]:
    """Programme years (hours / 2000, rounded to 0.5) as (min, max) over the rows that have
    hours; (None, None) when none do."""
    years = [round(h / _HOURS_PER_YEAR * 2) / 2 for h in hours if h is not None]
    return (min(years), max(years)) if years else (None, None)


def _levels(education: dict[int, float]) -> tuple[list[Level], dict[str, float]]:
    """(headline levels, share by bucket)."""
    shares: dict[str, float] = defaultdict(float)
    for category, share in education.items():
        shares[BUCKETS[category]] += share
    ranked = sorted(shares.items(), key=lambda kv: (-kv[1], BUCKET_ORDER.index(kv[0])))
    headline = [(b, s) for b, s in ranked if s >= _MIN_SHARE][:_HEADLINE_MAX] or ranked[:1]
    return [Level(bucket=b, share=round(s, 2)) for b, s in headline], dict(shares)


def _fields(
    cips: list[tuple[str, str]],
) -> tuple[list[str] | None, list[Specialisation] | None, list[str]]:
    """(fields, specialisations, more) from CIP (code, title) pairs: the first 6 by code."""
    ordered = sorted(cips)
    shown, rest = ordered[:_MAX_FIELDS], ordered[_MAX_FIELDS:]
    more = [title for _, title in rest]
    if not shown:
        return None, None, more
    series = {code[:5] for code, _ in shown}
    if len(series) <= 1:
        return [title for _, title in shown], None, more
    titles = dict(ordered)
    groups: dict[str, list[str]] = {}
    for code, title in shown:
        groups.setdefault(code[:5], []).append(title)
    specialisations = [
        # The series' own general title when O*NET links it, else its first programme.
        Specialisation(series_title=titles.get(f"{key}00", programs[0]), programs=programs)
        for key, programs in groups.items()
    ]
    return None, specialisations, more


_NOF_MARKER = re.compile(r"\(\s*nof\s*\)", re.IGNORECASE)
# A military specialty code: a short parenthesised token of letters and digits with a digit in it,
# such as "(3m0x1)". Longer parentheticals ("(Existing Title: Machine Operator 1)") are kept.
_DIGIT_PAREN = re.compile(r"\(\s*(?=[0-9A-Za-z]*\d)[0-9A-Za-z]{3,6}\s*\)")
_MIL_ONLY = re.compile(r"\(\s*mil\s+only\s*\)", re.IGNORECASE)


def _clean_apprenticeship_title(raw: str) -> str | None:
    """A RAPIDS title without its "(Nof)" marker, or None for a military title: a specialty code
    such as "(3m0x1)" (a short parenthesised token with a digit) or a "(Mil Only)" marker."""
    if _DIGIT_PAREN.search(raw) or _MIL_ONLY.search(raw):
        return None
    text = _NOF_MARKER.sub(" ", raw)
    text = re.sub(r"\s+", " ", text).replace(" ,", ",")
    return text.strip(" ,") or None


def _title_key(title: str) -> tuple[str, ...]:
    """Case-insensitive identity; "Chief, Cook" and "Cook, Chief" share a key."""
    return tuple(sorted(part.strip().lower() for part in title.split(",")))


def _apprenticeship_titles(rows: list[tuple[str, int | None]], title: str) -> list[str]:
    """Up to 3 distinct, cleaned RAPIDS titles, those close to the occupation's own name first.
    Cleaning (military codes dropped, "(Nof)" stripped, reversed variants merged) happens before
    the cut, so a cleaned-out title lets the next one in. May be empty."""
    stems = {w.lower().rstrip("s") for w in title.replace(",", " ").split() if len(w) >= 4}

    def rank(t: str) -> tuple[bool, bool, int, str]:
        low = t.lower()
        return ("(" in t, not any(s in low for s in stems), len(t), t)

    cleaned = {c for t, _ in rows if (c := _clean_apprenticeship_title(t))}
    unique: dict[tuple[str, ...], str] = {}
    for t in sorted(cleaned, key=rank):
        unique.setdefault(_title_key(t), t)
    return list(unique.values())[:_MAX_APPRENTICESHIP_TITLES]


def _experience_line(dist: dict[int, float] | None) -> str | None:
    category = _modal(dist or {})
    if category is None:
        return None
    if category == 1:
        return "Experience: usually none"
    return f"Experience: usually {RW_WORDS[category]} in related work"


def _training_line(label: str, dist: dict[int, float] | None, words: dict[int, str]) -> str | None:
    category = _modal(dist or {})
    return f"{label}: usually {words[category]}" if category is not None else None


def compose_routes(
    *,
    title: str,
    family: str,
    education: dict[int, float],
    training: dict[str, dict[int, float]],
    cips: list[tuple[str, str]],
    apprenticeships: list[tuple[str, int | None]],
) -> Routes:
    """Routes from already-loaded rows. `cips` are (cip_code, title); `apprenticeships` are
    (RAPIDS title, term hours or None)."""
    levels, shares = _levels(education)
    distribution = [
        Level(bucket=b, share=round(shares[b], 2)) for b in BUCKET_ORDER if shares.get(b, 0) > 0
    ]
    ladder: list[LadderStep] = []
    fields, specialisations, more = _fields(cips)
    if education:
        rw_mode = _modal(training.get("RW", {}))
        research = (rw_mode is not None and rw_mode >= _RESEARCH_RW_MIN) or (
            family == _ENGINEERING_SCIENCE
        )
        buckets = [b for b in BUCKET_ORDER if shares.get(b, 0.0) >= _MIN_SHARE]
        if _BACHELORS in buckets:
            ladder.append(LadderStep(step=FOUNDATION_STEP, note=FOUNDATION_NOTE))
        for bucket in buckets:
            step = LadderStep(step=bucket)
            if bucket in _FIELD_BUCKETS:
                step.fields, step.specialisations, step.more_fields = fields, specialisations, more
            if bucket == _PHD and research:
                step.note = RESEARCH_NOTE
            ladder.append(step)

    apprenticeship = None
    if apprenticeships:
        low, high = apprenticeship_years([h for _, h in apprenticeships])
        apprenticeship = Apprenticeship(
            titles=_apprenticeship_titles(apprenticeships, title), years_min=low, years_max=high
        )

    return Routes(
        levels=levels,
        distribution=distribution,
        ladder=ladder,
        apprenticeship=apprenticeship,
        training=Training(
            on_the_job=_training_line("On the job", training.get("OJ"), OJ_WORDS),
            on_site=_training_line("On-site training", training.get("PT"), PT_WORDS),
            experience=_experience_line(training.get("RW")),
        ),
        licence_note=apprenticeship is not None and family == _TRADES,
        source_note=SOURCE_NOTE,
        empty=not education,
        # With no education data there is no ladder to hang the fields on, so they stand alone.
        fields=None if education else fields,
        specialisations=None if education else specialisations,
        more_fields=[] if education else more,
    )


def _format_years(low: float | None, high: float | None) -> str | None:
    if low is None or high is None:
        return None
    figure = f"{low:g}" if low == high else f"{low:g}–{high:g}"
    return f"about {figure} years in US programmes"


def format_for_context(routes: Routes, title: str) -> str:
    """Routes as plain lines for Vantage's context: the headline, then the evidence."""
    lines = [f"## Routes in for {title} (the career the user is viewing; {SOURCE_NOTE})"]
    if routes.empty:
        lines.append(NO_EDUCATION_DATA)
        parts = []
        if routes.fields:
            parts.append("fields: " + "; ".join(routes.fields))
        for group in routes.specialisations or []:
            parts.append(f"{group.series_title}: {'; '.join(group.programs)}")
        if routes.more_fields:
            parts.append("more fields: " + "; ".join(routes.more_fields))
        if parts:
            lines.append(f"- {FIELDS_ONLY_LABEL} | " + " | ".join(parts))
    else:
        lines.append(
            "Usually: " + " · ".join(f"{lv.bucket} ({lv.share:g}%)" for lv in routes.levels)
        )
        for step in routes.ladder:
            parts = [step.step]
            if step.fields:
                parts.append("fields: " + "; ".join(step.fields))
            for group in step.specialisations or []:
                parts.append(f"{group.series_title}: {'; '.join(group.programs)}")
            if step.more_fields:
                parts.append("more fields: " + "; ".join(step.more_fields))
            if step.note:
                parts.append(step.note)
            lines.append("- " + " | ".join(parts))
    if routes.apprenticeship:
        parts = [
            "; ".join(routes.apprenticeship.titles),
            _format_years(routes.apprenticeship.years_min, routes.apprenticeship.years_max),
        ]
        detail = "; ".join(p for p in parts if p)
        label = "Apprenticeship: paid training while working"
        lines.append(f"{label} ({detail})" if detail else label)
        lines.append(APPRENTICESHIP_NOTE)
    lines.extend(
        t
        for t in (routes.training.on_the_job, routes.training.on_site, routes.training.experience)
        if t
    )
    if routes.licence_note:
        lines.append(LICENCE_NOTE)
    return "\n".join(lines)


_cache: dict[str, Routes] = {}


def reset_cache() -> None:
    _cache.clear()


async def build_routes(code: str, db: AsyncSession) -> Routes:
    """Routes for an O*NET-SOC code, cached in-process (the data is static after the load).
    Raises UnknownCareer for a code that is not an occupation."""
    if code in _cache:
        return _cache[code]
    occ = (
        await db.execute(
            select(OnetOccupation.title, OnetOccupation.family).where(OnetOccupation.code == code)
        )
    ).first()
    if occ is None:
        raise UnknownCareer(code)
    education = {
        c: s
        for c, s in (
            await db.execute(
                select(OnetEducation.category, OnetEducation.share).where(
                    OnetEducation.code == code
                )
            )
        ).all()
    }
    training: dict[str, dict[int, float]] = defaultdict(dict)
    for scale, category, share in (
        await db.execute(
            select(OnetTraining.scale, OnetTraining.category, OnetTraining.share).where(
                OnetTraining.code == code
            )
        )
    ).all():
        training[scale][category] = share
    cips = [
        (c, t)
        for c, t in (
            await db.execute(
                select(CipProgram.cip_code, CipProgram.title)
                .join(OnetCip, OnetCip.cip_code == CipProgram.cip_code)
                .where(OnetCip.code == code)
            )
        ).all()
    ]
    apprenticeships = [
        (t, h)
        for t, h in (
            await db.execute(
                select(OnetApprenticeship.title, OnetApprenticeship.term_hours).where(
                    OnetApprenticeship.code == code
                )
            )
        ).all()
    ]
    result = compose_routes(
        title=occ.title,
        family=occ.family,
        education=education,
        training=dict(training),
        cips=cips,
        apprenticeships=apprenticeships,
    )
    _cache[code] = result
    return result
