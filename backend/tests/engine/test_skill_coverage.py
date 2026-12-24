"""Every skill the app suggests, and what people commonly write on a CV, matches without the AI
matcher on the full committed snapshot."""

import re
from pathlib import Path

import pytest

from app.engine import normalise
from app.engine.load import load_onet_if_empty
from app.engine.normalise import normalise_skills

BACKEND = Path(__file__).resolve().parents[2]
SNAPSHOT = BACKEND / "data" / "onet" / "onet_snapshot.json.gz"
FRONTEND = BACKEND.parent / "frontend"

CV_SKILLS = [
    "data entry",
    "pivot tables",
    "spreadsheets",
    "Microsoft Office",
    "MS Office",
    "PowerPoint",
    "Word",
    "Google Sheets",
    "typing",
    "report writing",
    "public speaking",
    "presentation skills",
    "teamwork",
    "leadership",
    "time management",
    "problem solving",
    "sales",
    "negotiation",
    "bookkeeping",
    "cash handling",
    "call handling",
    "event planning",
    "event organization",
    "training",
    "cooking",
    "driving",
    "editing",
    "translation",
    "social media",
    "project management",
]


def suggested_skills() -> list[str]:
    source = (FRONTEND / "src" / "lib" / "skills.ts").read_text(encoding="utf-8")
    body = source.split("SKILL_OPTIONS: string[] = [", 1)[1].split("];", 1)[0]
    return re.findall(r'"([^"]+)"', body)


@pytest.fixture
async def full_db(session_factory):
    normalise.reset_cache()
    await load_onet_if_empty(session_factory, SNAPSHOT)
    async with session_factory() as session:
        yield session
    normalise.reset_cache()


async def _unmatched(skills, db) -> list[str]:
    return [s.raw for s in await normalise_skills(skills, db, llm=None) if not s.matched]


async def test_every_suggested_and_cv_skill_matches_without_the_ai(full_db):
    # The backend image holds no frontend; CI and a checkout do.
    suggested = suggested_skills() if FRONTEND.is_dir() else []
    assert not FRONTEND.is_dir() or len(suggested) > 100
    assert await _unmatched(suggested + CV_SKILLS, full_db) == []


async def test_office_tools_add_no_elements(full_db):
    skills = ["Excel", "pivot tables", "spreadsheets", "Microsoft Office", "MS Office"]
    skills += ["PowerPoint", "Word", "Google Sheets"]
    matched = await normalise_skills(skills, full_db, llm=None)
    assert [(s.raw, s.element_ids) for s in matched if s.element_ids] == []
    assert all(s.tech_examples for s in matched)


def test_every_alias_names_real_onet_entries():
    import gzip
    import json

    from app.engine.tech_map import SKILL_ALIASES

    with gzip.open(SNAPSHOT, "rt", encoding="utf-8") as fh:
        snap = json.load(fh)
    elements = {e["id"] for e in snap["elements"]}
    tech = {t["example"] for o in snap["occupations"] for t in o["tech"]}
    wrong = [
        (key, entry)
        for key, alias in SKILL_ALIASES.items()
        for entry in [*alias.elements, *alias.tech]
        if entry not in elements and entry not in tech
    ]
    assert wrong == []
