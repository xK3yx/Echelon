"""
LLM-based structured extraction from resume text.

Two-attempt strategy:
  Attempt 1: temperature=0.3, standard prompt
  Attempt 2: temperature=0.1, stricter prompt (no markdown, minimal output)

Raises ValueError("extraction_failed") if both attempts fail validation.
"""

from __future__ import annotations

import json
import logging

from pydantic import ValidationError

from app.llm import client as groq
from app.services.resume.schemas import LLMResumeOutput

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

_SYSTEM = """\
You are a resume parser. Extract structured information from the resume text provided.

If the text is NOT a resume (e.g. a research paper, cover letter, news article, or other
document), respond with exactly:
{"is_resume": false, "reason": "<brief explanation>"}

If it IS a resume, respond with this JSON object:
{
  "is_resume": true,
  "name": "<full name or null>",
  "email": "<email address or null>",
  "skills": ["<skill listed in a Skills section>", ...],
  "experience_skills": ["<skill shown in an experience or project bullet>", ...],
  "education_level": "<high_school|diploma|bachelors|masters|phd or null>",
  "interests": ["<professional domain or topic>", ...],
  "years_experience": <approximate total years of work experience as integer or null>,
  "summary": "<1-2 sentence professional summary or null>",
  "confidence": <0.0–1.0 reflecting how complete and clear the extraction was>
}

For "experience_skills", read every experience, project and certification bullet, in all jobs
(part-time and non-technical ones too), and name what the person did as a short, plain skill,
for example "A/B testing", "Tableau", "First aid" or "Cataloguing". Do not repeat or rephrase
anything already in "skills" (no "SQL queries" when "SQL" is listed). List certifications first,
then at most 3 skills per job or project, so that every job is covered. At most 15 in total, and
only what the text shows. Use an empty list for either field when there is nothing.

Respond ONLY with valid JSON. No markdown fences, no explanation outside the JSON.\
"""

_SYSTEM_STRICT = _SYSTEM + (
    "\n\nCRITICAL: Output ONLY the raw JSON object. "
    "Do not wrap in ```json``` or add any surrounding text."
)

# Only the first 6 000 characters are sent to stay within token budget
_MAX_TEXT_CHARS = 6_000

# Most skills an import returns (the profile form takes up to 60)
_MAX_SKILLS = 40


def _merge_skills(listed: list[str], shown: list[str]) -> list[str]:
    """Skills-section items first, then the bullets', without case-insensitive repeats."""
    merged: dict[str, str] = {}
    for raw in [*listed, *shown]:
        skill = raw.strip()
        if skill:
            merged.setdefault(skill.casefold(), skill)
    return list(merged.values())[:_MAX_SKILLS]


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------


async def extract_via_llm(
    text: str,
    model: str,
) -> tuple[LLMResumeOutput, list[str]]:
    """
    Extract structured resume fields via Groq.

    Returns:
        (LLMResumeOutput, warnings)

    Raises:
        ValueError("extraction_failed") if both attempts fail.
        GroqError — if the API key is missing or the API returns non-200.
    """
    warnings: list[str] = []
    attempts = [
        (0.3, _SYSTEM),
        (0.1, _SYSTEM_STRICT),
    ]

    for attempt_idx, (temperature, system_prompt) in enumerate(attempts):
        try:
            resp = await groq.chat_completion(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": f"Parse this resume:\n\n{text[:_MAX_TEXT_CHARS]}",
                    },
                ],
                temperature=temperature,
                max_tokens=1_200,
                response_format={"type": "json_object"},
            )
            raw_content = resp["choices"][0]["message"]["content"]
            parsed_data = json.loads(raw_content)
            output = LLMResumeOutput(**parsed_data)
            output.skills = _merge_skills(output.skills, output.experience_skills)
            return output, warnings

        except (ValidationError, json.JSONDecodeError, KeyError) as exc:
            logger.warning("resume_extract attempt=%d failed: %s", attempt_idx + 1, exc)
            if attempt_idx == 0:
                warnings.append("First extraction attempt failed; retried with a stricter prompt.")
            else:
                raise ValueError("extraction_failed") from exc

    # Should be unreachable, but satisfies type checkers
    raise ValueError("extraction_failed")
