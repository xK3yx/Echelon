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
- The only numbers you may use are the count of transferable skills, the \
count of gaps, the job_zone, and importance values rounded to one decimal \
place. Never write any other number, percentage, duration or salary.
- interest_codes are RIASEC letters: R Realistic, I Investigative, \
A Artistic, S Social, E Enterprising, C Conventional. Name only the \
interests whose letters are listed.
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
