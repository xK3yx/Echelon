import json

import pytest
from sqlalchemy import select

from app.engine.llm import GroqLlm, llm_or_none
from app.engine.normalise import normalise_skills
from app.llm.client import GroqError
from app.models.onet import OnetElement


class FakeLlm:
    def __init__(self, returns=None, raises=None, raw=None, choose=None):
        self.returns, self.raises, self.raw, self.choose = returns, raises, raw, choose
        self.calls = []

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        self.calls.append(messages)
        if self.raises:
            raise self.raises
        if self.choose:
            return json.dumps(self.choose(offered_ids(messages)))
        return self.raw if self.raw is not None else json.dumps(self.returns)


def offered_ids(messages):
    """Candidate ids listed in the prompt, in order."""
    listing = messages[-1]["content"].split("Candidates:\n", 1)[1]
    return [line.split(": ", 1)[0] for line in listing.splitlines()]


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


async def test_llm_is_offered_every_element_and_at_most_15_tech(db_with_fixture):
    all_ids = set((await db_with_fixture.execute(select(OnetElement.id))).scalars().all())
    fake = FakeLlm(returns={"ids": []})
    await normalise_skills(["Cooking"], db_with_fixture, llm=fake)
    offered = offered_ids(fake.calls[0])
    tech = [i for i in offered if i.startswith("tech:")]
    assert {i for i in offered if not i.startswith("tech:")} == all_ids
    assert 0 < len(tech) <= 15


async def test_llm_listing_marks_the_kind_of_each_element(db_with_fixture):
    fake = FakeLlm(returns={"ids": []})
    await normalise_skills(["Cooking"], db_with_fixture, llm=fake)
    listing = fake.calls[0][-1]["content"]
    assert "2.C.4.a: Mathematics (knowledge)" in listing
    assert any(line.endswith("(skill)") for line in listing.splitlines())


async def test_llm_pick_of_an_element_with_no_name_overlap_is_accepted(db_with_fixture):
    # "Cooking" shares nothing with the food-production element's name.
    food = (
        (
            await db_with_fixture.execute(
                select(OnetElement.id).where(OnetElement.name.ilike("%food%"))
            )
        )
        .scalars()
        .first()
    )
    assert food
    fake = FakeLlm(choose=lambda offered: {"ids": [food]})
    [s] = await normalise_skills(["Cooking"], db_with_fixture, llm=fake)
    assert s.element_ids == [food] and s.matched


async def test_llm_id_that_was_not_offered_is_dropped(db_with_fixture):
    fake = FakeLlm(returns={"ids": ["9.Z.9.z", "tech:Python"]})
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=fake)
    offered = offered_ids(fake.calls[0])
    assert "tech:Python" not in offered
    assert s.element_ids == [] and s.tech_examples == [] and s.matched is False


async def test_llm_offered_tech_id_adds_example_and_its_elements(db_with_fixture):
    fake = FakeLlm(choose=lambda offered: {"ids": ["tech:Python"]})
    [s] = await normalise_skills(["pyth"], db_with_fixture, llm=fake)
    assert "tech:Python" in offered_ids(fake.calls[0])
    assert s.tech_examples == ["Python"] and s.matched
    assert "2.B.3.e" in s.element_ids


async def test_llm_unoffered_tech_id_is_dropped(db_with_fixture):
    fake = FakeLlm(returns={"ids": ["tech:Unknown"]})
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=fake)
    assert s.tech_examples == [] and s.matched is False


async def test_empty_database_is_not_cached(session_factory):
    from app.engine import normalise
    from app.engine.load import load_onet_if_empty
    from tests.engine.conftest import FIXTURE

    normalise.reset_cache()
    async with session_factory() as db:
        [s] = await normalise_skills(["python"], db, llm=None)
    assert s.matched is False and normalise._cache == {}
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as db:
        [s] = await normalise_skills(["python"], db, llm=None)
    normalise.reset_cache()
    assert s.matched is True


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


# ---- curated skill aliases


async def test_machine_learning_alias_gives_elements_and_tech(db_with_fixture):
    [s] = await normalise_skills(["Machine learning"], db_with_fixture, llm=None)
    assert s.matched
    assert {"2.C.4.a", "2.C.3.a", "2.B.3.e"} <= set(s.element_ids)
    assert {"TensorFlow", "PyTorch", "Scikit-learn", "Keras"} <= set(s.tech_examples)


@pytest.mark.parametrize(
    "skill, tech",
    [
        ("Data visualization", {"Tableau", "Microsoft Power BI"}),
        ("data visualisation", {"Tableau", "Microsoft Power BI"}),
        ("SQL", {"Structured query language SQL"}),
    ],
)
async def test_tech_only_aliases_take_elements_from_the_commodity_map(db_with_fixture, skill, tech):
    [s] = await normalise_skills([skill], db_with_fixture, llm=None)
    assert s.matched and tech <= set(s.tech_examples)
    assert s.element_ids  # via the commodity map (data / database)


async def test_alias_is_case_insensitive(db_with_fixture):
    a, b = await normalise_skills(
        ["MACHINE LEARNING", "  machine learning "], db_with_fixture, None
    )
    assert a.element_ids == b.element_ids and a.tech_examples == b.tech_examples and a.matched


async def test_alias_skips_entries_the_release_lacks(db_with_fixture, monkeypatch):
    from app.engine import normalise as mod
    from app.engine.tech_map import SkillAlias

    monkeypatch.setitem(
        mod.SKILL_ALIASES,
        "quantum cooking",
        SkillAlias(elements=("9.Z.9.z", "2.B.3.e"), tech=("No Such Tool", "Python")),
    )
    [s] = await normalise_skills(["Quantum cooking"], db_with_fixture, llm=None)
    assert "9.Z.9.z" not in s.element_ids and "No Such Tool" not in s.tech_examples
    assert "2.B.3.e" in s.element_ids and s.tech_examples == ["Python"]


async def test_alias_that_resolves_to_nothing_adds_nothing(db_with_fixture, monkeypatch):
    from app.engine import normalise as mod
    from app.engine.tech_map import SkillAlias

    monkeypatch.setitem(
        mod.SKILL_ALIASES, "ghost", SkillAlias(elements=("9.Z.9.z",), tech=("Nope",))
    )
    [s] = await normalise_skills(["ghost"], db_with_fixture, llm=None)
    assert not s.matched and s.element_ids == [] and s.tech_examples == []


async def test_alias_runs_before_fuzzy_and_llm(db_with_fixture, monkeypatch):
    from app.engine import normalise as mod
    from app.engine.tech_map import SkillAlias

    fake = FakeLlm(returns={"ids": ["2.A.1.c"]})
    [s] = await normalise_skills(["machine learning"], db_with_fixture, llm=fake)
    assert fake.calls == [] and s.matched

    # Fuzzy would match "Programing" to the Programming element; an alias for it wins.
    monkeypatch.setitem(mod.SKILL_ALIASES, "programing", SkillAlias(elements=("2.C.4.a",)))
    [s] = await normalise_skills(["Programing"], db_with_fixture, llm=None)
    assert s.element_ids == ["2.C.4.a"]


async def test_exact_match_beats_alias(db_with_fixture, monkeypatch):
    from app.engine import normalise as mod
    from app.engine.tech_map import SkillAlias

    monkeypatch.setitem(mod.SKILL_ALIASES, "python", SkillAlias(elements=("2.C.4.a",)))
    [s] = await normalise_skills(["python"], db_with_fixture, llm=None)
    assert "2.C.4.a" not in s.element_ids and "Python" in s.tech_examples


async def test_llm_ids_are_capped_at_four_in_the_models_order(db_with_fixture):
    from app.engine.normalise import LLM_MAX_IDS

    assert LLM_MAX_IDS == 4
    fake = FakeLlm(
        choose=lambda offered: {"ids": [i for i in offered if not i.startswith("tech:")][:7]}
    )
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=fake)
    els = [i for i in offered_ids(fake.calls[0]) if not i.startswith("tech:")]
    assert s.element_ids == sorted(els[:4])


async def test_llm_cap_counts_only_valid_ids(db_with_fixture):
    def choose(offered):
        els = [i for i in offered if not i.startswith("tech:")]
        return {"ids": ["bogus.1", els[0], "bogus.2", els[1], els[2], els[3], els[4], els[5]]}

    fake = FakeLlm(choose=choose)
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=fake)
    els = [i for i in offered_ids(fake.calls[0]) if not i.startswith("tech:")]
    assert s.element_ids == sorted(els[:4])
