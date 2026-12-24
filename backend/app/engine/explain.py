"""Explanations the evidence can back. The model may only word facts that are in the
evidence object; anything else is rejected and replaced by a template built from it."""

from __future__ import annotations

import gzip
import json
import logging
import re
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path
from typing import Literal

from app.config import settings
from app.engine.llm import LlmClient
from app.llm.client import GroqError
from app.llm.prompts import build_explanation_messages
from app.schemas.engine import Evidence

logger = logging.getLogger("uvicorn.error")

MAX_WORDS = 60
# What one career sends the model, and the answer budget for all of them together.
WORDING_SKILLS = 4
WORDING_GAPS = 2
MIN_ANSWER_TOKENS = 1000
MAX_ANSWER_TOKENS = 3000
_WORD_RE = re.compile(r"\b[\w'-]+\b")
_NUMBER_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])")
_SPELLED = {
    w: i
    for i, w in enumerate(
        "one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(),
        start=1,
    )
}
_SPELLED_RE = re.compile(r"\b(" + "|".join(_SPELLED) + r")\b", re.IGNORECASE)
# The evidence holds no durations, so no explanation may mention time or a percentage,
# whatever number is or is not attached ("a year", "several months", "50 %").
_TIME_RE = re.compile(
    r"\b(?:minute|hour|day|week|month|year)s?\b|\bper[\s-]?cent\b|\bpercent(?:age)?s?\b|%",
    re.IGNORECASE,
)
# Plain language: no O*NET jargon ("job zone") and no bare RIASEC letters like "(I)".
_JARGON_RE = re.compile(r"\bjob[\s-]?zones?\b|\([RIASEC]\)", re.IGNORECASE)
# The explanation speaks to the person, never about "the user".
_THIRD_PERSON_RE = re.compile(r"\b(?:the|this)\s+user\b|\buser['’]s\b", re.IGNORECASE)
INTEREST_NAMES = {
    "R": "Realistic",
    "I": "Investigative",
    "A": "Artistic",
    "S": "Social",
    "E": "Enterprising",
    "C": "Conventional",
}
_BACKEND_DIR = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def _snapshot_element_names() -> frozenset[str]:
    """Names of every element and work style in the committed O*NET snapshot."""
    path = Path(settings.onet_snapshot_path)
    if not path.is_absolute():
        path = _BACKEND_DIR / path
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        snap = json.load(fh)
    return frozenset(e["name"] for e in snap["elements"]) | frozenset(
        w["name"] for w in snap["work_styles"]
    )


def _name_regex(names: Iterable[str]) -> re.Pattern | None:
    ordered = sorted({n for n in names if n}, key=len, reverse=True)
    if not ordered:
        return None
    body = "|".join(re.escape(n) for n in ordered)
    return re.compile(rf"(?<!\w)(?:{body})(?!\w)", re.IGNORECASE)


def _spans(pattern: re.Pattern | None, text: str) -> list[tuple[int, int, str]]:
    if pattern is None:
        return []
    return [(m.start(), m.end(), m.group(0)) for m in pattern.finditer(text)]


def _inside(span: tuple[int, int, str], covers: list[tuple[int, int, str]]) -> bool:
    return any(c[0] <= span[0] and span[1] <= c[1] for c in covers)


def _inside_longer(span: tuple[int, int, str], covers: list[tuple[int, int, str]]) -> bool:
    return _inside(span, [c for c in covers if c[1] - c[0] > span[1] - span[0]])


def user_skill_count(evidence: Evidence) -> int:
    """How many of the user's own skills carry over (one skill can cover several elements)."""
    return len({t.user_skill for t in evidence.transferable})


def evidence_for_llm(evidence: Evidence) -> dict:
    """Only what the wording needs, to keep one request for every career small: the top
    transferable skills and gaps, interests by name rather than RIASEC letter, the preparation
    label, and the count of the user's skills that carry over."""
    skills = sorted(evidence.transferable, key=lambda t: -t.importance)[:WORDING_SKILLS]
    gaps = sorted(evidence.gaps, key=lambda g: -g.importance)[:WORDING_GAPS]
    return {
        "transferable": [{"your_skill": t.user_skill, "covers": t.element_name} for t in skills],
        "user_skill_count": user_skill_count(evidence),
        "gaps": [g.element_name for g in gaps],
        "interests": [INTEREST_NAMES[c] for c in evidence.interest_codes if c in INTEREST_NAMES],
        "styles_aligned": evidence.styles_aligned,
        "job_zone_label": evidence.job_zone_label,
    }


def _fill_copied_fields(text: str, evidence: Evidence) -> str:
    """The model sometimes writes a field's name where its value belongs; put the value in.
    The preparation label starts with a capital, which is wrong inside a sentence."""
    fields = {
        "user_skill_count": str(user_skill_count(evidence)),
        "job_zone_label": evidence.job_zone_label,
    }
    for name, value in fields.items():
        text = text.replace(name, value)
    label = evidence.job_zone_label
    return re.sub(rf"(?<=[\w,;] ){re.escape(label)}", label[:1].lower() + label[1:], text)


def _allowed_numbers(evidence: Evidence) -> set[float]:
    values = [round(t.importance, 1) for t in evidence.transferable]
    values += [round(g.importance, 1) for g in evidence.gaps]
    values += [evidence.job_zone, len(evidence.transferable), len(evidence.gaps)]
    values += [user_skill_count(evidence)]
    return {float(v) for v in values}


def validate_explanation(
    text: str,
    evidence: Evidence,
    occ_title: str,
    all_titles: set[str],
    *,
    element_names: Iterable[str] | None = None,
) -> list[str]:
    """Problems found in `text`; an empty list means it is backed by the evidence."""
    problems: list[str] = []
    text = text.strip()
    if not text:
        return ["the explanation is empty"]

    if len(_WORD_RE.findall(text)) > MAX_WORDS:
        problems.append(f"longer than {MAX_WORDS} words")

    occ_spans = _spans(_name_regex([occ_title]), text)
    # The user's own skill phrases, where the text writes them in full: a career title or an
    # element name inside a longer one ("transformer models") is the user's word, not ours.
    own_spans = [
        span
        for phrase in {t.user_skill.strip() for t in evidence.transferable}
        for span in _spans(_name_regex([phrase]), text)
    ]

    # Numbers: digits and spelled-out one..twenty.
    allowed_nums = _allowed_numbers(evidence)
    bad_numbers: list[str] = []
    for m in _NUMBER_RE.finditer(text):
        if float(m.group(0)) not in allowed_nums and not _inside(
            (m.start(), m.end(), ""), occ_spans
        ):
            bad_numbers.append(m.group(0))
    for m in _SPELLED_RE.finditer(text):
        if float(_SPELLED[m.group(1).lower()]) not in allowed_nums and not _inside(
            (m.start(), m.end(), ""), occ_spans
        ):
            bad_numbers.append(m.group(0))
    for n in dict.fromkeys(bad_numbers):
        problems.append(f"number not in the evidence: {n}")

    for m in _TIME_RE.finditer(text):
        problems.append(f"time or percentage not in the evidence: {m.group(0)}")

    for m in _JARGON_RE.finditer(text):
        problems.append(f"jargon instead of plain words: {m.group(0)}")

    for m in _THIRD_PERSON_RE.finditer(text):
        problems.append(f'write "you" and "your", not: {m.group(0)}')

    # Element and work-style names.
    allowed_names = (
        {t.element_name for t in evidence.transferable}
        | {g.element_name for g in evidence.gaps}
        | set(evidence.styles_aligned)
    )
    allowed_lower = {n.lower() for n in allowed_names}
    known = set(_snapshot_element_names() if element_names is None else element_names)
    known |= allowed_names
    element_spans = _spans(_name_regex(known), text)
    for span in element_spans:
        if span[2].lower() in allowed_lower or _inside(span, occ_spans):
            continue
        if not _inside_longer(span, own_spans):
            problems.append(f"skill or work style not in the evidence: {span[2]}")

    # RIASEC names: only those whose letter is in interest_codes.
    allowed_interests = {
        INTEREST_NAMES[c].lower() for c in evidence.interest_codes if c in INTEREST_NAMES
    }
    for span in _spans(_name_regex(INTEREST_NAMES.values()), text):
        if span[2].lower() in allowed_interests:
            continue
        if _inside(span, element_spans) or _inside(span, occ_spans):
            continue
        problems.append(f"interest not in the evidence: {span[2]}")

    # Other career titles.
    others = [t for t in all_titles if t.lower() != occ_title.lower()]
    for span in _spans(_name_regex(others), text):
        if not (_inside(span, occ_spans) or _inside_longer(span, own_spans)):
            problems.append(f"another career is mentioned: {span[2]}")

    return list(dict.fromkeys(problems))


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def template_explanation(evidence: Evidence, occ_title: str) -> str:
    """Plain sentences built straight from the evidence. Clauses with no data are omitted."""
    sentences: list[str] = []

    skills = sorted(evidence.transferable, key=lambda t: -t.importance)
    names = list(dict.fromkeys(t.element_name for t in skills))[:2]
    # Count the user's own skills, not the O*NET elements they cover.
    n = user_skill_count(evidence)
    if n == 1:
        sentences.append(f"One of your skills carries over, covering {_join(names)}.")
    elif n > 1:
        sentences.append(f"{n} of your skills carry over, including {_join(names)}.")

    interests = [INTEREST_NAMES[c] for c in evidence.interest_codes if c in INTEREST_NAMES]
    if interests:
        label = "interest" if len(interests) == 1 else "interests"
        sentences.append(f"It matches your {_join(interests)} {label}.")

    if evidence.gaps:
        gap = max(evidence.gaps, key=lambda g: g.importance)
        sentences.append(f"The main gap is {gap.element_name}.")

    if not sentences:
        return f"{occ_title} is in your results based on your profile."
    return " ".join(sentences)


async def _ask(
    jobs: dict[str, tuple[Evidence, str]],
    llm: LlmClient,
    problems: dict[str, list[str]] | None,
) -> dict | None:
    """One request for every career in `jobs`: the reply by code ({} if it is not a JSON
    object, or Groq could not make one), or None when the call itself failed."""
    careers = {
        code: {"career": title, **evidence_for_llm(evidence)}
        for code, (evidence, title) in jobs.items()
    }
    messages = build_explanation_messages(
        json.dumps(careers, separators=(",", ":"), ensure_ascii=False), problems
    )
    budget = min(MAX_ANSWER_TOKENS, max(MIN_ANSWER_TOKENS, 200 + 120 * len(jobs)))
    try:
        raw = await llm.complete(messages, max_tokens=budget, temperature=0.2, json_mode=True)
    except Exception as exc:  # noqa: BLE001 - any failure falls back to the templates
        logger.warning("explanations: the model call failed (%s)", type(exc).__name__)
        return {} if isinstance(exc, GroqError) and exc.code == "json_validate_failed" else None
    try:
        reply = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return reply if isinstance(reply, dict) else {}


async def explain_all(
    jobs: dict[str, tuple[Evidence, str]],
    all_titles: set[str],
    llm: LlmClient | None,
) -> dict[str, tuple[str, Literal["llm", "template"]]]:
    """An explanation for every career in `jobs` (code -> (evidence, title)).

    All of them are worded by one request. Those that fail validation are sent back together,
    once, as is everything when the reply is not a JSON object; whatever still fails gets its
    template. Any other failed call is not retried: it would only repeat a failing call (a 429,
    say)."""
    done: dict[str, tuple[str, Literal["llm", "template"]]] = {}
    pending, problems = dict(jobs), None
    for attempt in (1, 2):
        if llm is None or not pending:
            break
        reply = await _ask(pending, llm, problems)
        if reply is None:
            break
        problems = {}
        for code, (evidence, title) in pending.items():
            text = reply.get(code)
            if not isinstance(text, str):
                problems[code] = ["no explanation was returned"]
                continue
            text = _fill_copied_fields(text, evidence)
            found = validate_explanation(text, evidence, title, all_titles)
            if found:
                problems[code] = found
            else:
                done[code] = (text.strip(), "llm")
        if problems:
            logger.warning("explanations: attempt %d rejected %s", attempt, problems)
        pending = {code: pending[code] for code in problems}
    for code, (evidence, title) in jobs.items():
        done.setdefault(code, (template_explanation(evidence, title), "template"))
    return done
