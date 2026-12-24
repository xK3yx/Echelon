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
evidence. For each career write 2 short sentences, at most 60 words in all, in \
plain, friendly English, using ONLY facts in that career's evidence.

What to say:
- Sentence 1: which of your skills carry over to this work. Name them in their \
own words ("your_skill"), two or three at most. Do not translate them into \
O*NET names or match them up one by one; "covers" is background only.
- Sentence 2: the main thing to learn (the first entry in "gaps"; leave it out \
if there is none) and how much preparation the career needs.
- Interests or work styles: only if there is room, only in passing, and never \
as a list.
- Start each explanation differently from the others: vary the first words and \
the shape of the sentence.

Sentence shapes to rotate through, never the same one twice in a row. Write your \
own too:
- "[skill] and [skill] are a good start here. Next would be [gap], and the career \
needs [preparation]."
- "You already have [skill], which carries over to this work. [gap] is the main thing \
to learn; the career needs [preparation]."
- "This job lets you use [skill] and [skill]. Expect to learn [gap], as the \
career needs [preparation]."

Rules:
- Use only skill, knowledge and work-style names that appear in that career's evidence.
- Speak to the reader directly: say "you" and "your". Never refer to them in the third person.
- Never write any number, percentage, duration or salary. The one exception: if \
you say how many of the reader's skills carry over, write the value of \
user_skill_count, never the field's name.
- To describe how much preparation the career needs, use the words of \
job_zone_label. It is what the career requires, not what the reader has: write \
"the career needs ...". Never write "job zone".
- Name only the interests listed in interests, by their full names. Never \
write a RIASEC letter such as "(I)".
- Never mention another career.
- Write ordinary words in lower case inside a sentence, even when the evidence \
starts them with a capital: "training", not "Training". Keep the capitals of \
real names such as Excel or English and of the names in gaps.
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
