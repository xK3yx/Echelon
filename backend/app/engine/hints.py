"""Why a profile's results are likely to be broad (scoring addendum, section C)."""

from typing import Literal

from app.engine import config

ProfileHint = Literal["few_skills", "flat_interests"]


def profile_hints(riasec: dict[str, float], total_skills: int) -> list[ProfileHint]:
    """The reasons a profile is sparse, in a fixed order; empty when it is not."""
    hints: list[ProfileHint] = []
    if total_skills < config.SPARSE["min_skills"]:
        hints.append("few_skills")
    values = list(riasec.values())
    if values and max(values) - min(values) < config.SPARSE["min_interest_spread"]:
        hints.append("flat_interests")
    return hints
