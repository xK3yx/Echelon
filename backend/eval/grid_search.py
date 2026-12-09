"""Calibration aid: search config.py thresholds against the persona targets.

Components do not depend on config, so each persona's occupations are scored once; fit is
recomputed per weight set from the components, and tiering is repeated per candidate
config through the production assign_tiers with config values patched in.
Read-only. Run: python -m eval.grid_search
"""

from __future__ import annotations

import asyncio
import itertools
from dataclasses import dataclass, replace

from app.database import AsyncSessionLocal
from app.engine import config
from app.engine.hints import profile_hints
from app.engine.interests import riasec_from_direct
from app.engine.normalise import NormalisedSkill
from app.engine.pipeline import load_occupations
from app.engine.score import assign_tiers, profile_from_normalised, score_occupation
from eval.freeze_skills import DEFAULT_FROZEN, load_frozen
from eval.run_eval import (
    DEFAULT_PERSONAS,
    CareerRow,
    expect_pass,
    load_personas,
    nonsense_hits,
    wildcard_check,
)


@dataclass
class Outcome:
    passes: int
    nonsense: int
    cross: int
    failed: list[str]
    strong_sizes: list[int]


def _career(s) -> CareerRow:
    c = s.components
    return CareerRow(s.code, s.code, s.family, s.tier, s.fit, c.interest, c.skills, c.work_style)


def evaluate(personas, scored_by_persona, hints_by_persona=None) -> Outcome:
    """Judge with run_eval's own rules, on CareerRows built from the tiered rows."""
    hints_by_persona = hints_by_persona or {}
    passes = nonsense = cross = 0
    failed: list[str] = []
    sizes: list[int] = []
    for p in personas:
        careers = [_career(s) for s in assign_tiers(scored_by_persona[p.id]) if s.tier]
        sizes.append(sum(c.tier == "strong" for c in careers))
        if expect_pass(p, careers, hints_by_persona.get(p.id, [])):
            passes += 1
        else:
            failed.append(p.id)
        nonsense += len(nonsense_hits(p, careers))
        cross += wildcard_check(careers).cross_family
    return Outcome(passes, nonsense, cross, failed, sizes)


async def main() -> None:
    personas = load_personas(DEFAULT_PERSONAS)
    frozen = load_frozen(DEFAULT_FROZEN)
    async with AsyncSessionLocal() as db:
        occs = await load_occupations(db)
    scored = {}
    hints = {}
    for p in personas:
        prof = profile_from_normalised(
            riasec_from_direct(p.profile.riasec_direct or {}),
            {k: float(v) for k, v in p.profile.work_styles.items()},
            [NormalisedSkill(**frozen.skills[s]) for s in p.profile.skills],
            p.profile.education_level,
        )
        scored[p.id] = [score_occupation(prof, o) for o in occs]
        hints[p.id] = profile_hints(prof.riasec, prof.total_skills)

    weight_sets = [(0.40, 0.40, 0.20), (0.35, 0.45, 0.20), (0.30, 0.50, 0.20), (0.45, 0.35, 0.20)]
    refit = {}
    for wi, ws_, ww in weight_sets:
        refit[(wi, ws_, ww)] = {
            pid: [
                replace(
                    s,
                    fit=round(
                        wi * s.components.interest
                        + ws_ * s.components.skills
                        + ww * s.components.work_style,
                        4,
                    ),
                )
                for s in rows
            ]
            for pid, rows in scored.items()
        }

    grid = {
        "weights": weight_sets,
        "cap": [config.CAPS["strong"]],  # the caps are fixed by the spec
        "s_skills": [0.15, 0.20, 0.25, 0.30],
        "s_int": [0.80, 0.85, 0.90],
        "t_int": [0.75, 0.80],
        "t_skills": [0.10, 0.125],
        "w_int": [0.75, 0.80],
        "w_ws": [0.75, 0.80],
        "w_skills": [0.10, 0.125],
    }
    keys = list(grid)
    results = []
    for values in itertools.product(*grid.values()):
        v = dict(zip(keys, values))
        if v["t_skills"] >= v["s_skills"] or v["w_skills"] > v["t_skills"]:
            continue
        config.CAPS = {"strong": v["cap"], "stretch": 4, "wildcard": 3}
        config.STRONG = {"skills_min": v["s_skills"], "interest_min": v["s_int"]}
        config.STRETCH = {"interest_min": v["t_int"], "skills_min": v["t_skills"]}
        config.WILDCARD = {
            "interest_min": v["w_int"],
            "work_style_min": v["w_ws"],
            "skills_max": v["w_skills"],
        }
        o = evaluate(personas, refit[v["weights"]], hints)
        results.append((o.passes, -o.nonsense, o.cross, v, o))
    results.sort(key=lambda r: (r[0], r[1], r[2]), reverse=True)
    # The skills-led door is searched on its own, around the best thresholds: it only adds to
    # Stretch, and a full cross product with the grid above would take hours.
    if results:
        best = results[0][3]
        config.CAPS = {"strong": best["cap"], "stretch": 4, "wildcard": 3}
        config.STRONG = {"skills_min": best["s_skills"], "interest_min": best["s_int"]}
        config.STRETCH = {"interest_min": best["t_int"], "skills_min": best["t_skills"]}
        config.WILDCARD = {
            "interest_min": best["w_int"],
            "work_style_min": best["w_ws"],
            "skills_max": best["w_skills"],
        }
        for percentile, interest_min in itertools.product([0.95, 0.97, 0.98], [0.55, 0.60, 0.65]):
            config.SKILLS_LED = {
                "percentile": percentile,
                "interest_min": interest_min,
                "reserved": 2,
            }
            o = evaluate(personas, refit[best["weights"]], hints)
            print(
                f"skills-led {percentile} {interest_min}: pass {o.passes}/12 "
                f"nonsense {o.nonsense} cross {o.cross}/12 fail {o.failed}"
            )

    for passes, neg_non, cross, v, o in results[:25]:
        print(
            f"pass {passes}/12 nonsense {-neg_non} cross {cross}/12 strong {o.strong_sizes} "
            f"fail {o.failed} {v}"
        )


if __name__ == "__main__":
    asyncio.run(main())
