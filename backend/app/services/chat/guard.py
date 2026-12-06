"""
Deterministic output guard: Vantage may only state a learning duration that is
a stored course length. Anything else is an invented estimate and is removed.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)

REPLACEMENT = "The data does not give a time estimate for this."

_WORDS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
    "forty|fifty|sixty|hundred"
)
# Thousands separators: comma, narrow no-break space, no-break space
_SEP = "[," + chr(0x202F) + chr(0xA0) + "]"
_GROUPED = re.compile(rf"\d{{1,3}}(?:{_SEP}\d{{3}})+")
_NUM = rf"(?:{_GROUPED.pattern}|\d+(?:[.,]\d+)?|(?:{_WORDS}))"
_UNIT = r"(?P<unit>minutes?|mins?|hours?|hrs?|days?|weeks?|wks?|months?|mos?|years?|yrs?)\b"
_DURATION = re.compile(
    rf"(?P<vague>\b(?:a\s+few|a\s+couple\s+of|several)\s+(?:minutes?|hours?|days?|weeks?|months?|years?)\b)"
    rf"|(?P<first>[≈~]?\s*{_NUM})(?:\s*{_UNIT}\s*)?"
    rf"(?:(?:\s*(?:-|–|—|to)\s*)(?P<second>[≈~]?\s*{_NUM}))?\s*{_UNIT.replace('unit', 'unit2')}",
    re.IGNORECASE,
)
_MINUTES = {
    "min": 1,
    "hour": 60,
    "hr": 60,
    "day": 1440,
    "week": 10080,
    "wk": 10080,
    "month": 43200,
    "mo": 43200,
    "year": 525600,
    "yr": 525600,
}
_WORD_VALUES = {
    w: v
    for w, v in zip(
        _WORDS.split("|"),
        (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 20, 30, 40, 50, 60, 100),
        strict=True,
    )
}
_SPLIT = re.compile(r"((?<=[.!?])\s+|\n+)")


def _value(token: str) -> float:
    token = token.strip().lstrip("≈~").strip().lower()
    if token in _WORD_VALUES:
        return float(_WORD_VALUES[token])
    if _GROUPED.fullmatch(token):
        return float(re.sub(_SEP, "", token))
    return float(token.replace(",", "."))


def _unit_minutes(unit: str) -> int:
    unit = unit.lower()
    for stem, minutes in _MINUTES.items():
        if unit.startswith(stem):
            return minutes
    raise ValueError(unit)


def _is_violation(sentence: str, allowed: set[int]) -> bool:
    for m in _DURATION.finditer(sentence):
        if m.group("vague"):
            return True
        per = _unit_minutes(m.group("unit2"))
        figures = [m.group("first")] + ([m.group("second")] if m.group("second") else [])
        if any(round(_value(f) * per) not in allowed for f in figures):
            return True
    return False


def find_violations(text: str, allowed: set[int]) -> list[str]:
    """Sentences of *text* that state a duration other than an allowed minute figure."""
    parts = _SPLIT.split(text)
    return [p.strip() for p in parts[::2] if p.strip() and _is_violation(p, allowed)]


def allowed_minutes(result: dict) -> set[int]:
    """Course lengths (and per-path totals of them) stored in a recommendation result."""
    allowed: set[int] = set()
    for career in result.get("careers", []):
        known: list[int] = []
        for step in career.get("path") or []:
            for course in step.get("courses", []):
                if course.get("duration_minutes") is not None:
                    known.append(int(course["duration_minutes"]))
        allowed.update(known)
        if known:
            allowed.add(sum(known))
    return allowed


def _replace(text: str, allowed: set[int]) -> str:
    parts = _SPLIT.split(text)
    for i in range(0, len(parts), 2):
        if parts[i].strip() and _is_violation(parts[i], allowed):
            parts[i] = REPLACEMENT
    return "".join(parts)


def corrective_message(violations: list[str]) -> str:
    quoted = " | ".join(violations)
    return (
        "Your reply stated learning times that are not in the data: "
        f"{quoted}. Rewrite the reply with no hours, days, weeks, months or years, "
        "no ranges and no estimates. Say the data gives no estimate and list only the "
        "stated course lengths."
    )


async def enforce(text: str, allowed: set[int], retry: Callable[[str], Awaitable[str]]) -> str:
    """Retry once with a corrective message; then replace any offending sentences."""
    violations = find_violations(text, allowed)
    if not violations:
        return text
    logger.warning("vantage guard: invented duration, retrying: %s", violations)
    text = (await retry(corrective_message(violations))).strip()
    remaining = find_violations(text, allowed)
    if not remaining:
        return text
    logger.warning("vantage guard: still invented after retry, replacing: %s", remaining)
    return _replace(text, allowed)
