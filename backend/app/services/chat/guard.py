"""
Deterministic output guard: Vantage may only state a learning duration that is
a stored course length. Anything else is an invented estimate and its sentence is
removed. The stock sentence is added, once, only when the person asked how long something takes.

A duration is allowed when its minute figure is a stored course length (or a
path total of them), or when its exact phrase already appears in the context
sent to the model (for example a job-zone label) or in the user's own message.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)

REPLACEMENT = "The data does not give a time estimate for this."
# What a reply becomes when every sentence of it had to go and nothing was asked about time.
NOTHING_LEFT = (
    "I can't give a reliable answer to that. Start with the main gap on the career's page and "
    "the first course in its learning path."
)

_WORDS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
    "fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|"
    "eighty|ninety|hundred"
)
_WORD_VALUES = dict(
    zip(
        _WORDS.split("|"),
        (*range(1, 21), 30, 40, 50, 60, 70, 80, 90, 100),
        strict=True,
    )
)

# Thousands separators: comma, narrow no-break space, no-break space
_SEP = "[," + chr(0x202F) + chr(0xA0) + "]"
_GROUPED = re.compile(rf"\d{{1,3}}(?:{_SEP}\d{{3}})+")
# Hyphen, en/em dash, non-breaking hyphen and friends
_DASHES = "".join(chr(c) for c in range(0x2010, 0x2016)) + chr(45)  # hyphen last: literal
_GAP = rf"[\s{_DASHES}]*"
_GAP1 = rf"[\s{_DASHES}]+"  # at least one space or dash
_RANGE = rf"\s*(?:[{_DASHES}]|to)\s*"
_APPROX = "[" + chr(0x2248) + "~]?"

_NUM = rf"(?:{_GROUPED.pattern}|\d+(?:[.,]\d+)?|\b(?:{_WORDS})\b)"
_UNIT_RE = r"(?:minutes?|mins?|hours?|hrs?|days?|weeks?|wks?|months?|mos?|years?|yrs?)\b"
_QUANT = (
    r"(?:one\s+and\s+a\s+half|half\s+an?|(?:a\s+)?couple(?:\s+of)?|(?:a\s+)?few|"
    r"several|some|many|an?)"
)

_DURATION = re.compile(
    r"(?P<hm>\d+\s*h(?:ours?|rs?)?\s*(?P<hm_m>\d+)\s*m(?:in(?:ute)?s?)?\b)"
    r"|(?P<glued>\b(?P<glued_n>\d+)(?P<glued_u>[hm])\b)"
    rf"|(?P<vague>\b{_QUANT}{_GAP1}{_UNIT_RE}(?!-to-))"
    rf"|(?P<num>{_APPROX}\s*(?P<first>{_NUM})(?:{_GAP}{_UNIT_RE})?"
    rf"(?:{_RANGE}(?P<second>{_APPROX}\s*{_NUM}))?{_GAP}(?P<unit>{_UNIT_RE[:-2]})\b)",
    re.IGNORECASE,
)

_UNIT_MINUTES = {
    **dict.fromkeys(("minute", "minutes", "min", "mins"), 1),
    **dict.fromkeys(("hour", "hours", "hr", "hrs"), 60),
    **dict.fromkeys(("day", "days"), 1440),
    **dict.fromkeys(("week", "weeks", "wk", "wks"), 10080),
    **dict.fromkeys(("month", "months", "mo", "mos"), 43200),
    **dict.fromkeys(("year", "years", "yr", "yrs"), 525600),
}
_ASKS_HOW_LONG = re.compile(
    r"\bhow\s+(?:long|soon|quickly|much\s+time|many\s+(?:hours|days|weeks|months|years))\b"
    r"|\btime\s+(?:does\s+)?it\s+takes?\b|\bduration\b",
    re.IGNORECASE,
)
_SAYS_NO_ESTIMATE = re.compile(
    r"\b(?:no|not\s+give\s+an?|doesn't\s+give\s+an?)\s+(?:time\s+)?estimate\b", re.IGNORECASE
)
_LIST_MARKER = re.compile(r"^(\s*)(\d+[.)]|[-*\u2022])(\s+)")
_SPLIT = re.compile(r"((?<=[.!?])\s+|\n+)")
_NORMALISE = re.compile(rf"[\s{_DASHES}]+")


def _norm(text: str) -> str:
    """Lower-case and collapse spacing, dashes and approximation marks."""
    return _NORMALISE.sub(" ", text.lower().replace(chr(0x2248), "").replace("~", "")).strip()


def _in_context(phrase: str, context: str) -> bool:
    """True if *phrase* occurs in the normalised context on word boundaries."""
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", context) is not None


def _value(token: str) -> float:
    token = token.strip().lstrip(chr(0x2248) + "~").strip().lower()
    if token in _WORD_VALUES:
        return float(_WORD_VALUES[token])
    if _GROUPED.fullmatch(token):
        return float(re.sub(_SEP, "", token))
    return float(token.replace(",", "."))


def _unit_minutes(unit: str) -> int:
    try:
        return _UNIT_MINUTES[unit.lower()]
    except KeyError:
        raise ValueError(f"not a duration unit: {unit!r}") from None


def _is_violation(sentence: str, allowed: set[int], context: str) -> bool:
    for m in _DURATION.finditer(sentence):
        if _in_context(_norm(m.group(0)), context):
            continue
        if m.group("vague"):
            return True
        if m.group("hm"):
            head = re.match(r"\d+", m.group("hm"))
            minutes = [int(head.group(0)) * 60 + int(m.group("hm_m"))]  # type: ignore[union-attr]
        elif m.group("glued"):
            per = 60 if m.group("glued_u").lower() == "h" else 1
            minutes = [int(m.group("glued_n")) * per]
        else:
            per = _unit_minutes(m.group("unit"))
            figures = [m.group("first")] + ([m.group("second")] if m.group("second") else [])
            minutes = [round(_value(f) * per) for f in figures]
        if any(x not in allowed for x in minutes):
            return True
    return False


def find_violations(text: str, allowed: set[int], context: str = "") -> list[str]:
    """Sentences of *text* that state a duration that is neither allowed nor in *context*."""
    ctx = _norm(context)
    parts = _SPLIT.split(text)
    return [p.strip() for p in parts[::2] if p.strip() and _is_violation(p, allowed, ctx)]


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


def asks_how_long(question: str) -> bool:
    return _ASKS_HOW_LONG.search(question) is not None


def _remove(text: str, allowed: set[int], context: str) -> str:
    """*text* without its offending sentences. A list item that loses all of them goes too,
    and the numbered items left are counted again."""
    ctx = _norm(context)
    lines: list[str] = []
    number = 0
    for line in text.split("\n"):
        marker = _LIST_MARKER.match(line)
        body = line[marker.end() :] if marker else line
        parts = _SPLIT.split(body)
        kept = [p for p in parts[::2] if p.strip() and not _is_violation(p, allowed, ctx)]
        if body.strip() and not kept:
            continue
        if marker and marker[2][0].isdigit():
            number += 1
            line = f"{marker[1]}{number}{marker[2][-1]}{marker[3]}{' '.join(kept)}"
        elif marker:
            line = marker[0] + " ".join(kept)
        else:
            # An indented line belongs to the item above it, so the count carries on.
            indent = body[: len(body) - len(body.lstrip())]
            number = 0 if body.strip() and not indent else number
            line = indent + " ".join(k.lstrip() for k in kept)
        lines.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def corrective_message(violations: list[str], asked: bool) -> str:
    quoted = " | ".join(violations)
    then = (
        "Say the data gives no estimate and list only the stated course lengths."
        if asked
        else "Do not mention time at all."
    )
    return (
        "Your reply stated learning times that are not in the data: "
        f"{quoted}. Rewrite the reply with no hours, days, weeks, months or years, "
        f"no ranges and no estimates. {then}"
    )


async def enforce(
    text: str,
    allowed: set[int],
    retry: Callable[[str], Awaitable[str]],
    context: str = "",
    question: str = "",
) -> str:
    """Retry once with a corrective message; then remove any offending sentences. The reply is
    never empty."""
    violations = find_violations(text, allowed, context)
    if not violations:
        return text
    asked = asks_how_long(question)
    logger.warning("vantage guard: invented duration, retrying: %s", violations)
    retried = ((await retry(corrective_message(violations, asked))) or "").strip()
    if not retried:
        retried = text
    remaining = find_violations(retried, allowed, context)
    if not remaining:
        return retried
    logger.warning("vantage guard: still invented after retry, removing: %s", remaining)
    kept = _remove(retried, allowed, context)
    if asked and not _SAYS_NO_ESTIMATE.search(kept):
        kept = f"{kept} {REPLACEMENT}".strip()
    return kept or NOTHING_LEFT
