"""Normalise free-text skills onto O*NET elements and technology examples.

The data decides; the LLM may only choose from candidates this module supplies.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field

from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.llm import LlmClient
from app.engine.tech_map import (
    COMMODITY_ELEMENTS,
    EVERYDAY_WORD_TOOLS,
    SKILL_ALIASES,
)
from app.models.onet import OnetElement, OnetMeta, OnetTech

logger = logging.getLogger(__name__)

FUZZY_THRESHOLD = 90
LLM_CANDIDATES = 15
LLM_MAX_IDS = 4
LLM_RETRY_BACKOFF_S = 2.0
# This many different skills with one identical answer means the model copied it.
COPIED_ANSWER_SKILLS = 3
LLM_CHUNK = 5
LLM_MAX_SINGLES = 6
# Least answer budget for one call. The model's hidden reasoning varies a lot on the same input
# and counts against it, so a budget scaled to a few skills can run out before the JSON is done.
LLM_MIN_TOKENS = 1000
_TECH_PREFIX = "tech:"
_sleep = asyncio.sleep  # swapped out in tests


@dataclass
class NormalisedSkill:
    raw: str
    element_ids: list[str] = field(default_factory=list)
    tech_examples: list[str] = field(default_factory=list)
    matched: bool = False
    # The AI matcher was needed but gave nothing usable, so an unmatched skill here means
    # "unknown", not "not in O*NET". Re-running later may match it.
    degraded: bool = False
    # Degraded because the matcher's answer was not believed (False: the call itself failed).
    unsure: bool = False


@dataclass
class _Index:
    elements: dict[str, str]  # id -> name
    element_kinds: dict[str, str]  # id -> "skill" | "knowledge"
    # lower(name) -> every id with that name (O*NET has "Mathematics" as a skill and a
    # knowledge area, and a user who names it has both)
    element_by_name: dict[str, list[str]]
    tech_by_lower: dict[str, str]  # lower(example) -> canonical example
    tech_to_elements: dict[str, list[str]]  # lower(example) -> curated element ids
    choices: dict[str, tuple[str, str]]  # candidate key -> (kind, id or example)


_cache: dict[str, _Index] = {}


def reset_cache() -> None:
    _cache.clear()


async def _load_index(db: AsyncSession) -> _Index:
    release = (
        await db.scalar(select(OnetMeta.release).order_by(OnetMeta.loaded_at.desc()).limit(1)) or ""
    )
    cached = _cache.get(release)
    if cached is not None:
        return cached

    rows = (await db.execute(select(OnetElement.id, OnetElement.name, OnetElement.kind))).all()
    elements = {r.id: r.name for r in rows}
    element_kinds = {r.id: r.kind for r in rows}
    element_by_name: dict[str, list[str]] = defaultdict(list)
    for eid in sorted(elements):
        element_by_name[elements[eid].lower()].append(eid)
    element_by_name = dict(element_by_name)

    pairs = (await db.execute(select(OnetTech.example, OnetTech.commodity).distinct())).all()
    tech_by_lower: dict[str, str] = {}
    per_tech: dict[str, set[str]] = defaultdict(set)
    for example, commodity in sorted(pairs):
        low = example.lower()
        tech_by_lower[low] = min(tech_by_lower.get(low, example), example)
        # Curated commodity map, keeping only ids this release has (see tech_map).
        per_tech[low].update(e for e in COMMODITY_ELEMENTS.get(commodity, ()) if e in elements)
    tech_to_elements = {tech: sorted(ids) for tech, ids in per_tech.items() if ids}

    choices: dict[str, tuple[str, str]] = {}
    for eid, name in elements.items():
        choices[name.lower()] = ("element", eid)
    for low, ex in tech_by_lower.items():
        choices.setdefault(low, ("tech", ex))

    index = _Index(
        elements, element_kinds, element_by_name, tech_by_lower, tech_to_elements, choices
    )
    if release:  # an empty database must not pin an empty index
        _cache[release] = index
    return index


def _add_tech(index: _Index, example: str, element_ids: set[str], techs: set[str]) -> None:
    techs.add(example)
    element_ids.update(index.tech_to_elements.get(example.lower(), []))


def _apply_alias(index: _Index, key: str, element_ids: set[str], techs: set[str]) -> None:
    """Add a curated alias's elements and tech, keeping only what this release has."""
    alias = SKILL_ALIASES.get(key)
    if alias is None:
        return
    element_ids.update(e for e in alias.elements if e in index.elements)
    for example in alias.tech:
        canonical = index.tech_by_lower.get(example.lower())
        if canonical is not None:
            _add_tech(index, canonical, element_ids, techs)


def _match_tools_in_phrase(index: _Index, raw: str, element_ids: set[str], techs: set[str]) -> None:
    """Tool names written inside a longer phrase ("Tableau dashboards"), longest first. Only
    the tool's exact spelling counts, and not one that is also an everyday word."""
    words = [w.strip(".,;:()[]") for w in raw.split()]
    start = 0
    while len(words) > 1 and start < len(words):
        for end in range(len(words), start, -1):
            text = " ".join(words[start:end])
            if text.lower() == "sql":  # not an O*NET tool name by itself
                _apply_alias(index, "sql", element_ids, techs)
            elif (
                len(text) > 1
                and text not in EVERYDAY_WORD_TOOLS
                and index.tech_by_lower.get(text.lower()) == text
            ):
                _add_tech(index, text, element_ids, techs)
            else:
                continue
            start = end
            break
        else:
            start += 1


def _fuzzy(
    index: _Index,
    skill: str,
    *,
    limit: int,
    cutoff: float = 0,
    scorer=fuzz.ratio,
    kind: str | None = None,
) -> list[tuple[str, float]]:
    keys = sorted(k for k, (kd, _) in index.choices.items() if kind is None or kd == kind)
    hits = process.extract(
        skill.strip().lower(), keys, scorer=scorer, limit=None, score_cutoff=cutoff
    )
    ranked = sorted(((key, score) for key, score, _ in hits), key=lambda h: (-h[1], h[0]))
    return ranked[:limit]


def _candidate_id(index: _Index, key: str) -> str:
    kind, value = index.choices[key]
    return value if kind == "element" else f"{_TECH_PREFIX}{value}"


def _offered_tech(index: _Index, skill: str) -> dict[str, tuple[str, str]]:
    """One skill's tech candidates. WRatio is more forgiving than the strict fuzzy gate, as
    these only feed the LLM."""
    return {
        _candidate_id(index, key): index.choices[key]
        for key, _ in _fuzzy(index, skill, limit=LLM_CANDIDATES, scorer=fuzz.WRatio, kind="tech")
    }


def _batch_messages(
    index: _Index, element_ids: list[str], skills: list[str], tech: list[dict]
) -> list[dict]:
    elements = "\n".join(
        f"{eid}: {index.elements[eid]} ({index.element_kinds[eid]})" for eid in element_ids
    )
    blocks = [
        f"Skill {n}: {skill}\nTools for skill {n}:\n"
        + "\n".join(f"{cid}: {value}" for cid, (_kind, value) in offered.items())
        for n, (skill, offered) in enumerate(zip(skills, tech, strict=True), start=1)
    ]
    return [
        {
            "role": "system",
            "content": (
                "You map each of a user's skills onto O*NET entries. For each skill, choose "
                "only ids from the Elements list or from that skill's own Tools list. Pick "
                "the elements and tools the skill directly is or demonstrates; prefer a few "
                "precise ids over many loose ones: at most 4 ids per skill, the most direct "
                'first. Reply with JSON: {"skills": {"<skill number>": [ids...]}}, one entry '
                "per skill number. Use [] for a skill when nothing fits."
            ),
        },
        {"role": "user", "content": f"Elements:\n{elements}\n\n" + "\n\n".join(blocks)},
    ]


async def _ask_llm(
    llm: LlmClient, index: _Index, skills: list[str], *, retries: int = 1
) -> list[list[str]] | None:
    """One LLM call for every skill: the candidate ids it picked for each, validated per skill
    against what that skill was offered. None when the call failed `retries + 1` times.

    Every element is always offered (there are only ~68, and tech names would otherwise swamp
    them in a fuzzy ranking); the element list is sent once, and each skill carries its own
    tech candidates."""
    element_ids = sorted(index.elements, key=lambda e: (index.elements[e].lower(), e))
    tech = [_offered_tech(index, skill) for skill in skills]
    messages = _batch_messages(index, element_ids, skills, tech)
    elements = set(element_ids)
    for attempt in range(retries + 1):
        try:
            text = await llm.complete(
                messages,
                max_tokens=min(4000, max(LLM_MIN_TOKENS, 100 + 120 * len(skills))),
                temperature=0.0,
                json_mode=True,
            )
            picked = json.loads(text)["skills"]
            if not isinstance(picked, dict):
                raise ValueError("skills is not an object")
            answers = [picked.get(str(n), []) for n in range(1, len(skills) + 1)]
            if not all(isinstance(ids, list) for ids in answers):
                raise ValueError("a skill's ids are not a list")
        except Exception as exc:  # any LLM failure: retry, then report it
            logger.warning(
                "skill normalisation LLM failed for %d skill(s) (attempt %d): %s",
                len(skills),
                attempt + 1,
                exc,
            )
            if attempt < retries:
                await _sleep(LLM_RETRY_BACKOFF_S)
            continue
        out = []
        for ids, offered in zip(answers, tech, strict=True):
            valid = [i for i in ids if isinstance(i, str) and (i in elements or i in offered)]
            out.append(list(dict.fromkeys(valid))[:LLM_MAX_IDS])
        return out
    return None


def _copied(skills: list[str], answers: list[list[str] | None]) -> set[int]:
    """Positions whose non-empty answer is shared, id for id, by too many different skills."""
    groups: dict[frozenset[str], list[int]] = defaultdict(list)
    for i, ids in enumerate(answers):
        if ids:
            groups[frozenset(ids)].append(i)
    return {
        i
        for members in groups.values()
        if len({skills[i].strip().casefold() for i in members}) >= COPIED_ANSWER_SKILLS
        for i in members
    }


async def _match_with_llm(
    llm: LlmClient, index: _Index, skills: list[str], *, retries: int
) -> tuple[list[list[str] | None], set[int]]:
    """The model's ids for each skill (None where it has none we can use), and the positions it
    answered without us believing it. A batch with a copied answer is thrown away and asked again
    in small chunks. Skills still copied after that are asked one at a time, where there is nothing
    to copy from, so that answer is believed; past LLM_MAX_SINGLES they are left unsure."""
    answers = await _ask_llm(llm, index, skills, retries=retries)
    if answers is None:
        return [None] * len(skills), set()
    if not _copied(skills, answers):
        return list(answers), set()
    logger.warning(
        "skill normalisation copied one answer across a batch of %d; retrying in chunks",
        len(skills),
    )
    retried: list[list[str] | None] = []
    for start in range(0, len(skills), LLM_CHUNK):
        chunk = skills[start : start + LLM_CHUNK]
        got = await _ask_llm(llm, index, chunk, retries=retries)
        retried.extend(got if got is not None else [None] * len(chunk))
    still_copied = sorted(_copied(skills, retried))
    for i in still_copied[:LLM_MAX_SINGLES]:
        alone = await _ask_llm(llm, index, [skills[i]], retries=retries)
        retried[i] = alone[0] if alone is not None else None
    unsure = set(still_copied[LLM_MAX_SINGLES:])
    for i in unsure:
        retried[i] = None
    return retried, unsure


async def normalise_skills(
    raw_skills: list[str], db: AsyncSession, llm: LlmClient | None, *, retries: int = 1
) -> list[NormalisedSkill]:
    """Map each skill by exact name, curated alias, a strict fuzzy match, then a tool named
    inside it. Every skill those leave unmatched goes to the LLM in one batched call (retried
    `retries` times; see `_match_with_llm` for copied answers). A skill the model could not
    be asked about, or whose answer is not believed (`unsure`), is marked `degraded` rather
    than reported as not in O*NET."""
    index = await _load_index(db)
    found: list[tuple[set[str], set[str]]] = []
    for raw in raw_skills:
        element_ids: set[str] = set()
        techs: set[str] = set()
        key = raw.strip().lower()

        if key in index.tech_by_lower:
            _add_tech(index, index.tech_by_lower[key], element_ids, techs)
        element_ids.update(index.element_by_name.get(key, []))

        if not (element_ids or techs):
            _apply_alias(index, key, element_ids, techs)

        if not (element_ids or techs):
            for hit, _score in _fuzzy(index, raw, limit=3, cutoff=FUZZY_THRESHOLD):
                kind, value = index.choices[hit]
                if kind == "element":  # every element with that name
                    element_ids.update(index.element_by_name[hit])
                else:
                    _add_tech(index, value, element_ids, techs)

        if not (element_ids or techs):
            _match_tools_in_phrase(index, raw, element_ids, techs)
        found.append((element_ids, techs))

    pending = [
        i
        for i, (raw, (element_ids, techs)) in enumerate(zip(raw_skills, found, strict=True))
        if not (element_ids or techs) and raw.strip()
    ]
    degraded: set[int] = set()
    unsure: set[int] = set()
    if pending and llm is not None:
        asked = [raw_skills[i] for i in pending]
        answers, doubted = await _match_with_llm(llm, index, asked, retries=retries)
        unsure.update(pending[k] for k in doubted)
        for i, ids in zip(pending, answers, strict=True):
            if ids is None:
                degraded.add(i)
                continue
            element_ids, techs = found[i]
            for cid in ids:
                if cid.startswith(_TECH_PREFIX):
                    _add_tech(index, cid[len(_TECH_PREFIX) :], element_ids, techs)
                else:
                    element_ids.add(cid)

    return [
        NormalisedSkill(
            raw=raw,
            element_ids=sorted(element_ids),
            tech_examples=sorted(techs),
            matched=bool(element_ids or techs),
            degraded=i in degraded,
            unsure=i in unsure,
        )
        for i, (raw, (element_ids, techs)) in enumerate(zip(raw_skills, found, strict=True))
    ]
