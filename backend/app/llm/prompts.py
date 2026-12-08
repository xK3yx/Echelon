"""LLM prompt templates for Echelon.

Builder functions produce the `messages` list expected by chat_completion().
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Explanation — Phase 2 engine
# Used in: engine/explain.py
# Temperature: 0.2   Max tokens: 90
# The model only words facts that code already put in the evidence object.
# ---------------------------------------------------------------------------

EXPLANATION_SYSTEM_PROMPT = """\
You explain why a career appears in someone's results. You are given an \
evidence object (JSON) and the career title. Write 1-3 plain sentences, \
at most 60 words, using ONLY facts in the evidence.

Rules:
- Use only skill, knowledge and work-style names that appear in the evidence.
- Speak to the reader directly: say "you" and "your". Never refer to them in the third person.
- Each transferable entry is an O*NET element one of their skills \
covers; several entries can come from one skill. To say how many of the \
reader's skills carry over, use user_skill_count, never the number of entries.
- The only numbers you may use are user_skill_count, the count of gaps, \
and importance values rounded to one decimal place. Never write any other \
number, percentage, duration or salary.
- To describe how much preparation the career needs, use the words of \
job_zone_label. It is what the career requires, not what the reader has: write \
"the career needs ...". Never write "job zone".
- Name only the interests listed in interests, by their full names. Never \
write a RIASEC letter such as "(I)".
- Never mention another career.
- Return plain text only: no lists, no markdown, no preamble.
"""


def build_explanation_messages(
    evidence_json: str, occ_title: str, problems: list[str] | None = None
) -> list[dict]:
    """Messages for the explanation call; `problems` adds a stricter retry instruction."""
    user_content = f"Career: {occ_title}\n\nEvidence:\n{evidence_json}"
    if problems:
        listed = "\n".join(f"- {p}" for p in problems)
        user_content += (
            "\n\nYour previous answer was rejected for these problems:\n"
            f"{listed}\n"
            "Write it again, strictly following every rule. Mention nothing that is "
            "not in the evidence and use no numbers other than those allowed."
        )
    return [
        {"role": "system", "content": EXPLANATION_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
