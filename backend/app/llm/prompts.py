"""LLM prompt templates for Echelon.

Builder functions produce the `messages` list expected by chat_completion().
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Explanations — Phase 2 engine
# Used in: engine/explain.py
# Temperature: 0.2   One request for every shown career.
# The model only words facts that code already put in the evidence.
# ---------------------------------------------------------------------------

EXPLANATION_SYSTEM_PROMPT = """\
You explain why careers appear in someone's results. You are given a JSON \
object: each key is a career code and each value is that career's title and \
evidence. For each career write 1-3 plain sentences, at most 60 words, using \
ONLY facts in that career's evidence.

Rules:
- Use only skill, knowledge and work-style names that appear in that career's evidence.
- Speak to the reader directly: say "you" and "your". Never refer to them in the third person.
- Each transferable entry is an O*NET element ("covers") that one of their skills \
covers; several entries can come from one skill. To say how many of the \
reader's skills carry over, write the value of user_skill_count, never the \
number of entries. Never write a field name such as "user_skill_count".
- The only number you may use is user_skill_count. Never write any other \
number, percentage, duration or salary.
- To describe how much preparation the career needs, use the words of \
job_zone_label. It is what the career requires, not what the reader has: write \
"the career needs ...". Never write "job zone".
- Name only the interests listed in interests, by their full names. Never \
write a RIASEC letter such as "(I)".
- Never mention another career.
- Plain text: no lists, no markdown.

Reply with JSON only: {"<career code>": "<explanation>", ...}, one entry for \
every career given.
"""


def build_explanation_messages(
    careers_json: str, problems: dict[str, list[str]] | None = None
) -> list[dict]:
    """Messages for the one explanation call; `problems` (by code) adds the retry instruction."""
    user_content = f"Careers:\n{careers_json}"
    if problems:
        listed = "\n".join(f"- {code}: {'; '.join(found)}" for code, found in problems.items())
        user_content += (
            "\nYour previous answers were rejected for these problems:\n"
            f"{listed}\n"
            "Write them again, strictly following every rule. Mention nothing that is "
            "not in the evidence and use no numbers other than those allowed."
        )
    return [
        {"role": "system", "content": EXPLANATION_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
