import json

import pytest

from app.engine.llm import GroqLlm, llm_or_none
from app.engine.normalise import normalise_skills
from app.llm.client import GroqError


class FakeLlm:
    def __init__(self, returns=None, raises=None, raw=None):
        self.returns, self.raises, self.raw = returns, raises, raw
        self.calls = []

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        self.calls.append(messages)
        if self.raises:
            raise self.raises
        return self.raw if self.raw is not None else json.dumps(self.returns)


async def test_python_maps_to_tech_and_programming(db_with_fixture):
    [s] = await normalise_skills(["python"], db_with_fixture, llm=None)
    assert "Python" in s.tech_examples and "2.B.3.e" in s.element_ids and s.matched


async def test_exact_element_name_matches(db_with_fixture):
    [s] = await normalise_skills(["programming"], db_with_fixture, llm=None)
    assert s.element_ids == ["2.B.3.e"] and s.matched


async def test_fuzzy_match_on_a_near_miss(db_with_fixture):
    [s] = await normalise_skills(["Programing"], db_with_fixture, llm=None)
    assert "2.B.3.e" in s.element_ids and s.matched


async def test_unmatched_skill_is_kept(db_with_fixture):
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=None)
    assert s.matched is False and s.raw == "Roblox scripting"
    assert s.element_ids == [] and s.tech_examples == []


async def test_output_is_deterministic_and_ordered(db_with_fixture):
    skills = ["python", "Roblox scripting", "Writing"]
    a = await normalise_skills(skills, db_with_fixture, llm=None)
    b = await normalise_skills(skills, db_with_fixture, llm=None)
    assert a == b and [x.raw for x in a] == skills


async def test_llm_cannot_invent_ids(db_with_fixture):
    fake = FakeLlm(returns={"ids": ["2.B.3.e", "NOT.A.REAL.ID"]})
    [s] = await normalise_skills(["writing software"], db_with_fixture, llm=fake)
    assert fake.calls
    assert "NOT.A.REAL.ID" not in s.element_ids


async def test_llm_valid_candidate_is_accepted(db_with_fixture):
    fake = FakeLlm(returns={"ids": ["2.A.1.c", "NOT.A.REAL.ID"]})
    [s] = await normalise_skills(["writing software"], db_with_fixture, llm=fake)
    assert s.element_ids == ["2.A.1.c"] and s.matched


async def test_llm_not_called_when_exact_match_found(db_with_fixture):
    fake = FakeLlm(returns={"ids": ["2.A.1.c"]})
    await normalise_skills(["python"], db_with_fixture, llm=fake)
    assert fake.calls == []


@pytest.mark.parametrize(
    "fake",
    [
        FakeLlm(raises=GroqError(500, "down")),
        FakeLlm(raises=TimeoutError()),
        FakeLlm(raw="not json"),
        FakeLlm(returns=["2.A.1.c"]),
        FakeLlm(returns={"ids": "2.A.1.c"}),
    ],
)
async def test_llm_failure_keeps_the_skill(db_with_fixture, fake):
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=fake)
    assert fake.calls
    assert s.matched is False and s.raw == "Roblox scripting"


def test_llm_or_none_follows_the_key(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "groq_api_key", "")
    assert llm_or_none() is None
    monkeypatch.setattr(settings, "groq_api_key", "gsk_real_looking_key")
    assert isinstance(llm_or_none(), GroqLlm)


def test_curated_map_ids_exist_in_the_full_snapshot():
    import gzip
    from pathlib import Path

    from app.engine.tech_map import COMMODITY_ELEMENTS

    full = Path(__file__).resolve().parents[2] / "data" / "onet" / "onet_snapshot.json.gz"
    with gzip.open(full, "rt", encoding="utf-8") as f:
        data = json.load(f)
    ids = {e["id"] for e in data["elements"]}
    commodities = {t["commodity"] for o in data["occupations"] for t in o["tech"]}
    used = {i for v in COMMODITY_ELEMENTS.values() for i in v}
    assert used <= ids, used - ids
    assert set(COMMODITY_ELEMENTS) <= commodities, set(COMMODITY_ELEMENTS) - commodities
