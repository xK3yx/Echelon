"""Scoring weights and tier thresholds. Starting values; tuned only in the persona eval."""

WEIGHTS = {"interest": 0.40, "skills": 0.40, "work_style": 0.20}
STRONG = {"skills_min": 0.55, "interest_min": 0.65}
STRETCH = {"interest_min": 0.65, "skills_min": 0.25}
WILDCARD = {"interest_min": 0.70, "work_style_min": 0.70, "skills_max": 0.25}
CAPS = {"strong": 3, "stretch": 4, "wildcard": 3}
CONSTELLATION_MIN_SHARED = 3
