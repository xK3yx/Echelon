"""Calibration aid: where each persona's expected careers score, component by component.

Scores every occupation with the production functions, using the frozen skill matches,
and prints for each persona the components of its expected codes (with their rank among
all occupations) and the spread of the skills component among its best-interest careers.
Read-only, like run_eval. Run: python -m eval.analyse_components
"""

from __future__ import annotations

import asyncio
import statistics

from app.database import AsyncSessionLocal
from app.engine.interests import riasec_from_direct
from app.engine.normalise import NormalisedSkill
from app.engine.pipeline import load_occupations
from app.engine.score import profile_from_normalised, score_occupation
from eval.freeze_skills import DEFAULT_FROZEN, load_frozen
from eval.run_eval import DEFAULT_PERSONAS, load_personas


async def main() -> None:
    personas = load_personas(DEFAULT_PERSONAS)
    frozen = load_frozen(DEFAULT_FROZEN)
    async with AsyncSessionLocal() as db:
        occs = await load_occupations(db)
    titles = {o.code: o.title for o in occs}
    for p in personas:
        norm = [NormalisedSkill(**frozen.skills[s]) for s in p.profile.skills]
        prof = profile_from_normalised(
            riasec_from_direct(p.profile.riasec_direct or {}),
            {k: float(v) for k, v in p.profile.work_styles.items()},
            norm,
            p.profile.education_level,
        )
        scored = sorted((score_occupation(prof, o) for o in occs), key=lambda s: -s.fit)
        rank = {s.code: i + 1 for i, s in enumerate(scored)}
        by = {s.code: s for s in scored}
        top_int = sorted(scored, key=lambda s: -s.components.interest)[:50]
        sk = [s.components.skills for s in top_int]
        print(
            f"\n== {p.id}  skills of top-50-interest: max {max(sk):.2f} "
            f"p90 {statistics.quantiles(sk, n=10)[-1]:.2f} median {statistics.median(sk):.2f}"
        )
        for c in p.expect_strong_any:
            s = by[c]
            k = s.components
            print(
                f"  {c} {titles[c][:38]:38} fit {s.fit:.2f} (#{rank[c]})  "
                f"I {k.interest:.2f} S {k.skills:.2f} W {k.work_style:.2f}"
            )


if __name__ == "__main__":
    asyncio.run(main())
