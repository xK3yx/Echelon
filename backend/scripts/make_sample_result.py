"""Make the landing page's sample result (Phase 3, Task 9).

Runs one labelled persona from `eval/personas.yaml` through the real engine, the same way
`eval/run_eval.py` does: `run_pipeline` with `llm=None` and the persona's AI skill matches
replayed from `eval/normalised_skills.json`, so no LLM is called and the output is repeatable.
It then keeps only what the landing star chart draws: per career the code, title, family,
tier, fit, ring, angle, dismissed and reserve; plus the constellations and the sample label.
Explanations, evidence, components, confidence, ids and the profile are left out.

Run inside the dev overlay backend container (the O*NET tables must be loaded) and write the
JSON to the frontend from the host:

    docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T backend \
        python scripts/make_sample_result.py > frontend/src/data/sample-result.json

`--persona ID` picks another persona; it must have a label in LABEL below.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas.engine import ResultsV2  # noqa: E402

DEFAULT_PERSONA = "switcher-accountant"

# The landing label's one-liner per persona: plain words, a made-up profile, nobody real.
LABEL: dict[str, str] = {
    "student-data": "a diploma IT student who likes data, statistics and design",
    "student-graphic-design": "a design student who works in the Adobe tools and Figma",
    "switcher-teacher": "a teacher thinking about a change of career",
    "switcher-accountant": "an accountant of eight years who wants a change but likes numbers",
}

# The only career fields the chart reads.
CAREER_KEYS = ("code", "title", "family", "tier", "fit", "ring", "angle", "dismissed", "reserve")


def sample_payload(results: ResultsV2, one_liner: str) -> dict[str, Any]:
    """The chart-only slice of a result: shown and reserve careers, constellations, a label.

    Placement is rounded to three places (enough for a pixel at any chart size); nothing is
    re-ranked or moved."""
    careers = [
        {
            "code": c.code,
            "title": c.title,
            "family": c.family,
            "tier": c.tier,
            "fit": round(c.fit, 3),
            "ring": round(c.ring, 3),
            "angle": round(c.angle, 3),
            "dismissed": c.dismissed,
            "reserve": c.reserve,
        }
        for c in results.careers
        if c.tier is not None or c.reserve is not None
    ]
    return {
        "version": 2,
        "label": f"Sample profile: {one_liner}",
        "careers": careers,
        "constellations": [list(pair) for pair in results.constellations],
    }


async def _run(persona_id: str) -> ResultsV2:
    from app.database import AsyncSessionLocal, engine
    from app.engine.interests import riasec_from_direct
    from app.engine.pipeline import run_pipeline
    from eval.freeze_skills import DEFAULT_FROZEN, load_frozen, previous_for
    from eval.run_eval import DEFAULT_PERSONAS, load_personas

    personas = {p.id: p for p in load_personas(DEFAULT_PERSONAS)}
    if persona_id not in personas:
        raise SystemExit(f"error: unknown persona {persona_id!r}")
    persona = personas[persona_id]
    frozen = load_frozen(DEFAULT_FROZEN)
    p = persona.profile
    row = SimpleNamespace(  # the fields run_pipeline reads from a Profile row
        skills=list(p.skills),
        riasec=riasec_from_direct(p.riasec_direct or {}),
        work_styles=dict(p.work_styles),
        education_level=p.education_level,
    )
    try:
        async with AsyncSessionLocal() as db:
            return await run_pipeline(
                row, db, None, [], previous=previous_for(persona, frozen)  # type: ignore[arg-type]
            )
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--persona", default=DEFAULT_PERSONA, choices=sorted(LABEL))
    args = ap.parse_args(argv)
    results = asyncio.run(_run(args.persona))
    payload = sample_payload(results, LABEL[args.persona])
    sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    shown = [c for c in payload["careers"] if c["tier"]]
    print(
        f"{args.persona}: {len(shown)} shown careers, "
        f"{len({c['family'] for c in shown})} families, "
        f"{len(payload['constellations'])} constellations",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
