"""
LLM-based course ranker.

Takes the raw candidate dicts from providers, for one or several skills, and asks the LLM
in one request to select and score the top 5 for each.

Uses groq_model_extraction (small model) — this is a straightforward
selection/scoring task, not deep reasoning.
"""

from __future__ import annotations

import json
import logging
from itertools import islice, zip_longest

from pydantic import BaseModel, Field, ValidationError

from app.config import settings
from app.llm import client as groq
from app.services.courses.schemas import Course

logger = logging.getLogger(__name__)

_SYSTEM = """\
You are a learning advisor. You are given skills an adult beginner wants to learn, each \
numbered, with its own numbered list of candidate courses. For each skill, select the best \
5 (or fewer) of its own candidates and score each for relevance.

Respond ONLY with valid JSON: one key per skill number, holding that skill's picks:
{"1": [{"n": <candidate number>, "score": <0.0-1.0>, "why": "<at most 12 words>"}], "2": [...]}

Rules:
- Pick only courses taught in English. Leave out any whose title or description shows \
another language. A course in English that teaches a language is fine.
- Only use candidate numbers from that skill's own list.
- score 1.0 = perfect match for the skill and a beginner; 0.0 = irrelevant.
- Order by score descending. At most 5 per skill.
- No markdown fences, no explanation outside the JSON.\
"""

# Candidates offered per skill, so one request for a whole path stays inside Groq's limit of
# tokens a minute.
_PER_SKILL = 10
_MAX_PICKS = 5
_ANSWER_TOKENS_PER_SKILL = 400
_MAX_ANSWER_TOKENS = 2500


class _Pick(BaseModel):
    n: int
    score: float = Field(ge=0.0, le=1.0)
    why: str


def _shortlist(candidates: list[dict]) -> list[dict]:
    """At most `_PER_SKILL`, taking from each provider in turn so none is crowded out."""
    by_provider: dict[str, list[dict]] = {}
    for c in candidates:
        by_provider.setdefault(c["provider"], []).append(c)
    queues = list(by_provider.values())
    turns = (c for row in zip_longest(*queues) for c in row if c is not None)
    return list(islice(turns, _PER_SKILL))


def _build_messages(items: list[tuple[str, list[dict]]]) -> list[dict]:
    blocks = []
    for i, (topic, candidates) in enumerate(items, start=1):
        lines = "\n".join(
            f"{n}. {c['title'][:90]!r} | {c['channel'][:30]!r} | {c['description'][:80]!r}"
            for n, c in enumerate(_shortlist(candidates), start=1)
        )
        blocks.append(f"Skill {i}: {topic}\n{lines}")
    return [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": "\n\n".join(blocks)},
    ]


def _course(c: dict, score: float, why: str) -> Course:
    return Course(
        title=c["title"],
        url=c["url"],
        provider=c["provider"],
        thumbnail=c.get("thumbnail"),
        channel=c["channel"],
        description=c["description"],
        relevance_score=score,
        rationale=why,
        duration_minutes=c.get("duration_minutes"),
    )


def _picked(answer: object, offered: list[dict]) -> list[Course]:
    """The courses one skill's answer picked; [] when it cannot be used."""
    if not isinstance(answer, list):
        return []
    picks: dict[int, Course] = {}
    for raw in answer:
        try:
            pick = _Pick.model_validate(raw)
        except ValidationError:
            continue
        if 1 <= pick.n <= len(offered):
            picks.setdefault(pick.n, _course(offered[pick.n - 1], pick.score, pick.why))
    return list(picks.values())[:_MAX_PICKS]


async def rank_many(items: list[tuple[str, list[dict]]]) -> list[tuple[list[Course], bool]]:
    """
    LLM-rank the candidates of every (topic, candidates) item in one request. For each, up to
    5 courses and whether its ranking fell back.

    An item falls back to its first 5 candidates unranked (score=0.5) when the call fails or
    its part of the reply picks nothing usable, so a list is never empty while candidates
    exist. The flag lets callers avoid keeping an unranked list (a brief rate limit should
    not last a month).
    """
    if not items:
        return []
    reply: dict = {}
    try:
        raw = await groq.chat_completion(
            model=settings.groq_model_extraction,
            messages=_build_messages(items),
            temperature=0.0,
            max_tokens=min(_MAX_ANSWER_TOKENS, 300 + _ANSWER_TOKENS_PER_SKILL * len(items)),
            response_format={"type": "json_object"},
        )
        parsed = json.loads(raw["choices"][0]["message"]["content"])
        if isinstance(parsed, dict):
            reply = parsed
    except Exception as exc:
        logger.warning("course_ranker: LLM failed (%s) — using unranked fallback", exc)

    out: list[tuple[list[Course], bool]] = []
    for i, (topic, candidates) in enumerate(items, start=1):
        courses = _picked(reply.get(str(i)), _shortlist(candidates))
        if courses:
            logger.info("course_ranker: ranked %d courses for '%s'", len(courses), topic)
            out.append((courses, False))
        else:
            unranked = "Ranking unavailable — shown in default order."
            out.append(([_course(c, 0.5, unranked) for c in candidates[:_MAX_PICKS]], True))
    return out
