import gzip
import json
from pathlib import Path

import pytest

from app.engine import normalise
from app.engine.evidence import build_evidence
from app.engine.load import load_onet_if_empty
from app.engine.normalise import NormalisedSkill
from app.engine.score import occupation_from_snapshot, profile_from_normalised

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "onet_small.json.gz"

# Pure (no database) fixtures for the scoring tests, read straight from the snapshot.
with gzip.open(FIXTURE, "rt", encoding="utf-8") as _fh:
    _SNAPSHOT = json.load(_fh)

OCC_LIST = sorted(
    (occupation_from_snapshot(o) for o in _SNAPSHOT["occupations"]), key=lambda o: o.code
)
OCC = {o.code: o for o in OCC_LIST}

_DATA_RIASEC = {"R": 2.0, "I": 6.5, "A": 3.0, "S": 2.0, "E": 2.5, "C": 5.0}
_DATA_STYLES = {
    "1.D.1.a": 4.5,
    "1.D.1.c": 4.5,
    "1.D.1.d": 3.5,
    "1.D.1.i": 3.0,
    "1.D.2.c": 3.0,
    "1.D.2.d": 3.5,
    "1.D.2.e": 3.5,
    "1.D.2.f": 3.0,
}
_DATA_SKILLS = [
    NormalisedSkill("Python", ["2.B.3.e"], ["Python"], True),
    NormalisedSkill("statistics", ["2.C.4.a", "2.A.1.e"], [], True),
    NormalisedSkill("computers", ["2.C.3.a"], [], True),
    NormalisedSkill("analysis", ["2.A.2.a", "2.B.2.i"], [], True),
    NormalisedSkill("writing reports", ["2.A.1.c", "2.A.1.a"], [], True),
    NormalisedSkill("underwater basket weaving", [], [], False),
]

NORMALISED_DATA = _DATA_SKILLS

# id -> (name, kind) for every element and work style in the snapshot.
ELEMENT_LOOKUP = {e["id"]: (e["name"], e["kind"]) for e in _SNAPSHOT["elements"]} | {
    w["id"]: (w["name"], "work_style") for w in _SNAPSHOT["work_styles"]
}

DATA_PROFILE = profile_from_normalised(_DATA_RIASEC, _DATA_STYLES, _DATA_SKILLS)
NO_SKILLS_PROFILE = profile_from_normalised(_DATA_RIASEC, _DATA_STYLES, [])
EVIDENCE_DS = build_evidence(
    DATA_PROFILE, OCC["15-2051.00"], NORMALISED_DATA, elements=ELEMENT_LOOKUP
)
TITLES = {o["title"] for o in _SNAPSHOT["occupations"]}
FLAT_NO_SKILLS_PROFILE = profile_from_normalised(dict.fromkeys("RIASEC", 4.0), {}, [])


@pytest.fixture
async def db_with_fixture(session_factory):
    """An AsyncSession over the test database loaded with the 30-occupation fixture."""
    normalise.reset_cache()
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as session:
        yield session
    normalise.reset_cache()
