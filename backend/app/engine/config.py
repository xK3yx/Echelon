"""Scoring weights and tier thresholds, calibrated on 2026-12-06.

The tier thresholds and caps were calibrated on the 12 owner-approved personas in
backend/eval/personas.yaml. See docs/eval/echelon-phase2-report.md for the method and results.
"""

WEIGHTS = {"interest": 0.40, "skills": 0.40, "work_style": 0.20}
STRONG = {"skills_min": 0.15, "interest_min": 0.80}
STRETCH = {"interest_min": 0.75, "skills_min": 0.125}
WILDCARD = {"interest_min": 0.75, "work_style_min": 0.75, "skills_max": 0.125}
CAPS = {"strong": 5, "stretch": 4, "wildcard": 3}
CONSTELLATION_MIN_SHARED = 3
