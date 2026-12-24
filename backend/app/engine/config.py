"""Scoring weights and tier thresholds, re-calibrated on 2026-12-06 for the blended skills score.

The tier thresholds and caps were calibrated on the 12 owner-approved personas in
backend/eval/personas.yaml, never on the held-out personas in personas_holdout.yaml. See
docs/eval/echelon-phase2-report.md for the method and results, and
docs/superpowers/specs/2026-12-06-echelon-phase2-scoring-addendum.md for the scoring rules.
"""

WEIGHTS = {"interest": 0.40, "skills": 0.40, "work_style": 0.20}
STRONG = {"skills_min": 0.15, "interest_min": 0.80}
STRETCH = {"interest_min": 0.75, "skills_min": 0.125}
WILDCARD = {"interest_min": 0.70, "work_style_min": 0.75, "skills_max": 0.25}
CAPS = {"strong": 3, "stretch": 4, "wildcard": 3}
# The second door into Stretch: skills above this share of all scored occupations and at least
# this interest. Up to `reserved` of Stretch's places are held for such careers.
SKILLS_LED = {"percentile": 0.95, "interest_min": 0.55, "reserved": 2}
# Most reserve careers (cut by a cap) sent as full cards per tier; the rest are index-only.
MORE_LIMIT = 12
CONSTELLATION_MIN_SHARED = 3
# Share of the skills score taken from user relevance (the rest is occupation coverage).
SKILLS_BLEND = 0.5

# Careers that need a much higher degree than the person holds: at these education levels, Stretch
# shows at most STRETCH_MAX_DEGREE_HEAVY careers in this job zone. The rest wait in its reserve.
DEGREE_HEAVY = {"job_zone": 5, "levels": ("high_school", "diploma")}
STRETCH_MAX_DEGREE_HEAVY = 1

# Highest O*NET job zone a career can have and still be Strong, by education level.
EDUCATION_MAX_ZONE = {"high_school": 3, "diploma": 4, "bachelors": 4, "masters": 5, "phd": 5}

# A profile is sparse (results will be broad) below this many skills, or when the highest
# interest rating minus the lowest is under this spread (1-7 scale).
SPARSE = {"min_skills": 3, "min_interest_spread": 2.0}
