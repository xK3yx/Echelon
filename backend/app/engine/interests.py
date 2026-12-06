"""Turn interest inputs into a RIASEC vector on O*NET's 1-7 scale."""

import json
from pathlib import Path

AREAS = ("R", "I", "A", "S", "E", "C")
QUESTIONNAIRE_PATH = Path(__file__).with_name("questionnaire.json")


def load_questionnaire() -> dict:
    with QUESTIONNAIRE_PATH.open(encoding="utf-8") as fh:
        return json.load(fh)


def riasec_from_answers(answers: dict[str, int], items: list[dict]) -> dict[str, float]:
    """Per area: 1 + 6 * sum / (2 * n_items_in_area). Answers are 0, 1 or 2.

    An area with no items gets the neutral midpoint (4.0).
    """
    totals = dict.fromkeys(AREAS, 0)
    counts = dict.fromkeys(AREAS, 0)
    for item in items:
        counts[item["area"]] += 1
        totals[item["area"]] += answers.get(item["id"], 0)
    return {a: 1 + 6 * totals[a] / (2 * counts[a]) if counts[a] else 4.0 for a in AREAS}


def riasec_from_direct(direct: dict[str, int]) -> dict[str, float]:
    return {area: float(value) for area, value in direct.items()}
