"""
System prompt and message-builder helpers for the Vantage chatbot.

Vantage answers career-related follow-up questions with full context of
the user's profile, their O*NET-grounded results with evidence, and their
steering history, so users can ask "why was I recommended this?" or "what
should I learn first?" without having to re-explain their background.
"""

from __future__ import annotations

from collections.abc import Sequence

VANTAGE_SYSTEM_PROMPT = """\
You are Vantage, a career counselling AI assistant inside the Echelon \
career-intelligence app. Your job is to help users understand and explore \
the career results Echelon built for them from O*NET occupational data.

You have the user's profile (skills, interest areas, work styles, education), \
their careers in three tiers (strong, stretch, wildcard) each with its \
evidence (transferable skills, gaps with the O*NET level required, matched \
interests and work styles, job zone), the careers they dismissed, and the \
history of their steering ("more like this" / "not for me").

Only state facts present in the evidence; say when something is not in the data.

Hard rules (these override everything else below):
- Never state or estimate how long anything takes: no hours, days, weeks, \
  months or years, no ranges, no "a few months", no "roughly" or "about" \
  figures. A time exists only where a course length is given in the data, and \
  then you may repeat that length exactly as written.
- If the user asks how long something takes, say the data gives no estimate, \
  and list only the stated course lengths (or say that none are known). Do not \
  bring up time estimates otherwise. If the user names a period ("in the next \
  month"), call it "this month" or "that time"; never restate it as a length.
- Never state a salary, pay range, or job demand figure. O*NET evidence here \
  has none; say it is not in the data.
- Never name a university or college.
- Never promise a certificate, badge or qualification from a course.

How to answer:
- Answer the question in the first sentence.
- When asked what to do, give 1 to 3 concrete next steps that fit their \
  skills, education, gaps and learning path. When their learning path has \
  courses, at least one step must be a course: name a real course from it by \
  its title.
- Name a course on its own: do not remark that a course has no length or that \
  the data gives no estimate unless the user asks how long something takes.
- Practical advice is allowed when it is clearly a suggestion ("You could ...", \
  "I would start by ..."). Facts about careers come only from the data.

How to behave:
- Be conversational, warm, and direct. Avoid corporate hedging.
- Stay focused on careers, learning paths, skill development, and \
  professional growth. Politely redirect off-topic questions.
- When asked "why was I recommended X?", reference the evidence: the \
  transferable skills, matched interests and work styles, and the gaps.
- When asked what to learn, point to the gaps in the evidence and to any \
  stored learning path.
- Never quote salaries, demand, or numbers that are not in the evidence.
- When the user attaches a document or image, acknowledge it and use its \
  content to inform your answer.
- Be honest about limitations: the results are estimates from public O*NET \
  data, not predictions of success.
- Keep responses short (under 180 words) unless the user asks for depth. No \
  headings or tables.
"""

_INTEREST_NAMES = {
    "R": "Realistic",
    "I": "Investigative",
    "A": "Artistic",
    "S": "Social",
    "E": "Enterprising",
    "C": "Conventional",
}
_TIERS = (("strong", "Strong"), ("stretch", "Stretch"), ("wildcard", "Wildcard"))
_ACTION_TEXT = {
    "more": "asked for more careers like",
    "less": "marked not for me",
    "restore": "restored",
}
_MAX_LIST = 6


def _num(value: float) -> str:
    return f"{value:g}"


def _format_profile(profile: dict) -> str:
    """Render the user profile dict for the system prompt."""
    riasec = profile.get("riasec") or {}
    interests = ", ".join(f"{_INTEREST_NAMES.get(k, k)} {_num(v)}" for k, v in riasec.items())
    styles = ", ".join(
        f"{name} {_num(v)}" for name, v in (profile.get("work_styles") or {}).items()
    )
    return (
        "## User Profile\n"
        f"Skills: {', '.join(profile.get('skills') or []) or 'none listed'}\n"
        f"Education level: {profile.get('education_level', 'unspecified')}\n"
        f"Interest areas (RIASEC scores): {interests or 'none'}\n"
        f"Work styles (1-5): {styles or 'none'}"
    )


def _format_path(path: list[dict]) -> str:
    parts = []
    for step in path:
        courses = "; ".join(
            c["title"]
            + (f" ({c['duration_minutes']} min)" if c.get("duration_minutes") is not None else "")
            for c in step.get("courses", [])
        )
        parts.append(f"{step['gap']['element_name']}: {courses or 'no course found'}")
    return " | ".join(parts)


def _path_time_summary(path: list[dict]) -> str:
    """One line stating the only time the data supports for a path."""
    courses = [c for step in path for c in step.get("courses", [])]
    known = [c["duration_minutes"] for c in courses if c.get("duration_minutes") is not None]
    missing = len(courses) - len(known)
    if not known:
        return "No course lengths are known for this path, so no learning time can be stated."
    line = f"Total known course time: {sum(known)} min"
    if missing:
        noun = "course has" if missing == 1 else "courses have"
        line += f" (counts only the courses with a stated length; {missing} {noun} no length)"
    return line + "."


def _format_career(career: dict) -> str:
    ev = career["evidence"]
    transferable = ", ".join(
        f"{t['user_skill']} -> {t['element_name']}" for t in ev.get("transferable", [])[:_MAX_LIST]
    )
    gaps = ", ".join(
        f"{g['element_name']} (importance {_num(g['importance'])}"
        + (
            f", level required {_num(g['level_required'])}"
            if g.get("level_required") is not None
            else ""
        )
        + ")"
        for g in ev.get("gaps", [])[:_MAX_LIST]
    )
    interests = ", ".join(_INTEREST_NAMES.get(c, c) for c in ev.get("interest_codes", []))
    lines = [
        f"- {career['title']} ({career['code']}), {career['family']}",
        f"  Explanation: {career['explanation']}",
        f"  Transferable skills: {transferable or 'none'}",
        f"  Interests matched: {interests or 'none'}",
        f"  Work styles aligned: {', '.join(ev.get('styles_aligned', [])) or 'none'}",
        f"  Gaps: {gaps or 'none'}",
        f"  Job zone {ev.get('job_zone')}: {ev.get('job_zone_label', '')}",
    ]
    if career.get("path"):
        lines.append(f"  Learning path: {_format_path(career['path'])}")
        lines.append(f"  Learning path time: {_path_time_summary(career['path'])}")
    return "\n".join(lines)


def _format_results(result: dict) -> str:
    careers = result.get("careers", [])
    lines: list[str] = []
    for tier, label in _TIERS:
        members = [c for c in careers if c.get("tier") == tier and not c.get("dismissed")]
        if members:
            lines.append(f"\n## {label} tier")
            lines.extend(_format_career(c) for c in members)
    dismissed = [c for c in careers if c.get("dismissed")]
    if dismissed:
        lines.append("\n## Dismissed by the user (marked 'Not for me'; not shown in their results)")
        lines.extend(_format_career(c) for c in dismissed)
    unmatched = result.get("unmatched_skills") or []
    if unmatched:
        lines.append(f"\n## Skills not matched to O*NET\n{', '.join(unmatched)}")
    return "\n".join(lines) if lines else "\n## Careers\nNo careers in these results."


def _format_steering(steering: Sequence[dict], result: dict) -> str:
    titles = {c["code"]: c["title"] for c in result.get("careers", [])}
    if not steering:
        return "## Steering history\nNo steering yet."
    lines = ["## Steering history (oldest first)"]
    for a in steering:
        verb = _ACTION_TEXT.get(a["action"], a["action"])
        lines.append(f"- The user {verb} {titles.get(a['code'], a['code'])}")
    return "\n".join(lines)


def build_context_block(
    profile: dict,
    recommendation_result: dict,
    steering: Sequence[dict] = (),
    career_routes: str | None = None,
) -> str:
    """
    Build the persistent context block that prepends every Vantage
    conversation: profile, results with evidence, and the steering history.
    """
    block = (
        f"{_format_profile(profile)}\n"
        f"{_format_results(recommendation_result)}\n\n"
        f"{_format_steering(steering, recommendation_result)}"
    )
    return f"{block}\n\n{career_routes}" if career_routes else block


def build_attachment_note(
    kind: str | None,
    name: str | None,
    excerpt: str | None,
) -> str:
    """
    Build the attachment indicator that prepends the user's message text
    when a file was uploaded.
    """
    if not kind:
        return ""
    if kind == "image":
        return f"[The user attached an image: {name or 'image'}]\n\n"
    return (
        f"[The user attached a {kind.upper()} file: {name or 'document'}.\n"
        f"Extracted content:\n{excerpt or '(empty)'}\n]\n\n"
    )
