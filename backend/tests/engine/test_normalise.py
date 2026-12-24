import json

import pytest
from sqlalchemy import select

from app.engine.llm import GroqLlm, llm_or_none
from app.engine.normalise import normalise_skills
from app.llm.client import GroqError
from app.models.onet import OnetElement


class FakeLlm:
    """Answers the batched normalisation prompt. `returns={"ids": [...]}` and `choose` (given
    one skill's offered ids, returning {"ids": [...]}) answer every skill in the batch alike;
    `raw` is sent as is; any other `returns` is sent as its JSON."""

    def __init__(self, returns=None, raises=None, raw=None, choose=None):
        self.returns, self.raises, self.raw, self.choose = returns, raises, raw, choose
        self.calls = []

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        self.calls.append(messages)
        if self.raises:
            raise self.raises
        if self.raw is not None:
            return self.raw
        numbers = skill_numbers(messages)
        if self.choose:
            return json.dumps(
                {"skills": {n: self.choose(offered_ids(messages, n))["ids"] for n in numbers}}
            )
        if isinstance(self.returns, dict) and set(self.returns) == {"ids"}:
            return json.dumps({"skills": {n: self.returns["ids"] for n in numbers}})
        return json.dumps(self.returns)


def skill_numbers(messages) -> list[str]:
    """The numbers of the skills in a batched prompt, in order."""
    return [
        line.split(":", 1)[0].removeprefix("Skill ")
        for line in messages[-1]["content"].splitlines()
        if line.startswith("Skill ")
    ]


def offered_ids(messages, skill: str = "1"):
    """Candidate ids offered to one skill, in order: every element, then its own tools."""
    content = messages[-1]["content"]
    elements = content.split("Elements:\n", 1)[1].split("\n\n", 1)[0]
    tools = content.split(f"Tools for skill {skill}:\n", 1)[1].split("\n\n", 1)[0]
    return [line.split(": ", 1)[0] for line in (elements + "\n" + tools).splitlines() if line]


@pytest.fixture(autouse=True)
def _no_backoff(monkeypatch):
    from app.engine import normalise as mod

    async def _instant(_seconds):
        return None

    monkeypatch.setattr(mod, "_sleep", _instant)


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
    await normalise_skills(["Beekeeping"], db_with_fixture, llm=fake)
    offered = offered_ids(fake.calls[0])
    tech = [i for i in offered if i.startswith("tech:")]
    assert {i for i in offered if not i.startswith("tech:")} == all_ids
    assert 0 < len(tech) <= 15


async def test_llm_listing_marks_the_kind_of_each_element(db_with_fixture):
    fake = FakeLlm(returns={"ids": []})
    await normalise_skills(["Beekeeping"], db_with_fixture, llm=fake)
    listing = fake.calls[0][-1]["content"]
    assert "2.C.4.a: Mathematics (knowledge)" in listing
    assert any(line.endswith("(skill)") for line in listing.splitlines())


async def test_llm_pick_of_an_element_with_no_name_overlap_is_accepted(db_with_fixture):
    # "Beekeeping" shares nothing with the food-production element's name.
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
    [s] = await normalise_skills(["Beekeeping"], db_with_fixture, llm=fake)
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
    assert len(fake.calls) == 2, "a failed call is retried once"
    assert s.matched is False and s.raw == "Roblox scripting"
    assert s.degraded is True, "a failed lookup is not the same as 'not in O*NET'"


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


# ---- batched AI matching


UNUSUAL = ["Roblox scripting", "Cake decorating", "Knot tying"]


async def test_every_unmatched_skill_goes_into_one_llm_call(db_with_fixture):
    fake = FakeLlm(returns={"ids": []})
    out = await normalise_skills(["python", *UNUSUAL], db_with_fixture, llm=fake)
    assert len(fake.calls) == 1
    prompt = fake.calls[0][-1]["content"]
    assert [ln for ln in prompt.splitlines() if ln.startswith("Skill ")] == [
        f"Skill {i}: {raw}" for i, raw in enumerate(UNUSUAL, start=1)
    ]
    assert prompt.count("Elements:") == 1, "the element list is sent once"
    assert [s.raw for s in out] == ["python", *UNUSUAL]
    assert [s.degraded for s in out] == [False] * 4


async def test_each_skill_is_offered_its_own_tools(db_with_fixture):
    from app.engine import normalise as mod

    index = await mod._load_index(db_with_fixture)
    fake = FakeLlm(returns={"ids": []})
    await normalise_skills(["pyth", "Roblox scripting"], db_with_fixture, llm=fake)
    for n, raw in (("1", "pyth"), ("2", "Roblox scripting")):
        tools = [i for i in offered_ids(fake.calls[0], n) if i.startswith("tech:")]
        expected = [
            mod._candidate_id(index, k)
            for k, _ in mod._fuzzy(
                index, raw, limit=mod.LLM_CANDIDATES, scorer=mod.fuzz.WRatio, kind="tech"
            )
        ]
        assert tools and tools == expected
    one = offered_ids(fake.calls[0], "1")
    two = offered_ids(fake.calls[0], "2")
    assert one != two


async def test_batched_ids_are_validated_per_skill(db_with_fixture):
    fake = FakeLlm(returns={"ids": []})
    await normalise_skills(["pyth", "Roblox scripting"], db_with_fixture, llm=fake)
    first_tools = [i for i in offered_ids(fake.calls[0], "1") if i.startswith("tech:")]
    second_tools = [i for i in offered_ids(fake.calls[0], "2") if i.startswith("tech:")]
    foreign = next(t for t in first_tools if t not in second_tools)
    element = offered_ids(fake.calls[0], "2")[0]

    reply = {"skills": {"1": [first_tools[0]], "2": [foreign, element, "bogus.9"]}}
    fake = FakeLlm(raw=json.dumps(reply))
    one, two = await normalise_skills(["pyth", "Roblox scripting"], db_with_fixture, llm=fake)
    assert one.tech_examples == [first_tools[0].removeprefix("tech:")]
    assert two.tech_examples == [], "a tool offered to another skill is dropped"
    assert two.element_ids == [element]


async def test_a_skill_missing_from_the_reply_is_simply_unmatched(db_with_fixture):
    fake = FakeLlm(raw=json.dumps({"skills": {"2": []}}))
    one, two = await normalise_skills(UNUSUAL[:2], db_with_fixture, llm=fake)
    assert not one.matched and not one.degraded and not two.matched and not two.degraded


async def test_a_failed_batch_is_retried_once_after_a_short_backoff(db_with_fixture, monkeypatch):
    from app.engine import normalise as mod

    sleeps: list[float] = []

    async def _record(seconds):
        sleeps.append(seconds)

    monkeypatch.setattr(mod, "_sleep", _record)

    class FlakyLlm(FakeLlm):
        async def complete(self, messages, **kw):
            if not self.calls:
                self.calls.append(messages)
                raise GroqError(429, "rate limited")
            return await super().complete(messages, **kw)

    fake = FlakyLlm(choose=lambda offered: {"ids": ["tech:Python"]})
    [s] = await normalise_skills(["pyth"], db_with_fixture, llm=fake)
    assert len(fake.calls) == 2 and sleeps == [mod.LLM_RETRY_BACKOFF_S]
    assert 0 < mod.LLM_RETRY_BACKOFF_S <= 5
    assert s.matched and s.tech_examples == ["Python"] and not s.degraded


async def test_a_batch_that_fails_twice_marks_every_skill_in_it_degraded(db_with_fixture):
    fake = FakeLlm(raises=GroqError(429, "rate limited"))
    out = await normalise_skills(["python", *UNUSUAL], db_with_fixture, llm=fake)
    assert len(fake.calls) == 2
    assert out[0].matched and not out[0].degraded
    assert all(s.degraded and not s.matched for s in out[1:])


async def test_without_retries_a_failure_is_not_retried(db_with_fixture):
    fake = FakeLlm(raises=GroqError(429, "rate limited"))
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=fake, retries=0)
    assert len(fake.calls) == 1 and s.degraded


async def test_a_degraded_skill_is_flagged_and_kept_out_of_unmatched(db_with_fixture):
    from types import SimpleNamespace

    from app.engine.pipeline import run_pipeline

    row = SimpleNamespace(
        skills=["python", "Roblox scripting"],
        riasec={a: 4.0 for a in "RIASEC"},
        work_styles={},
        education_level="masters",
    )
    down = FakeLlm(raises=GroqError(429, "rate limited"))
    results = await run_pipeline(row, db_with_fixture, down, [])
    assert results.normalisation_degraded is True
    assert results.unmatched_skills == []
    assert all(c.evidence.unmatched_skills == [] for c in results.careers)
    stored = {n.raw: n for n in results.normalised_skills}
    assert stored["Roblox scripting"].degraded is True

    fine = await run_pipeline(row, db_with_fixture, None, [])
    assert fine.normalisation_degraded is False
    assert fine.unmatched_skills == ["Roblox scripting"]

    # Steering replays the stored normalisation, flag included.
    again = await run_pipeline(row, db_with_fixture, None, [], previous=results)
    assert again.normalisation_degraded is True and again.unmatched_skills == []


# ---- names shared by more than one element


async def test_an_exact_name_credits_every_element_that_has_it(db_with_fixture):
    """O*NET has Mathematics as both a skill (2.A.1.e) and a knowledge area (2.C.4.a)."""
    [s] = await normalise_skills(["Mathematics"], db_with_fixture, llm=None)
    assert s.element_ids == ["2.A.1.e", "2.C.4.a"] and s.matched
    [lower] = await normalise_skills(["  mathematics "], db_with_fixture, llm=None)
    assert lower.element_ids == s.element_ids


async def test_a_fuzzy_hit_on_a_shared_name_credits_every_element(db_with_fixture):
    [s] = await normalise_skills(["Mathematic"], db_with_fixture, llm=None)
    assert {"2.A.1.e", "2.C.4.a"} <= set(s.element_ids)


async def test_the_llm_cap_still_applies_with_shared_names(db_with_fixture):
    from app.engine.normalise import LLM_MAX_IDS

    fake = FakeLlm(choose=lambda offered: {"ids": ["2.A.1.e", "2.C.4.a", *offered[:6]]})
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=fake)
    assert len(s.element_ids) <= LLM_MAX_IDS


# ---- physics, maths, research and psychology aliases


@pytest.mark.parametrize(
    "skill",
    [
        "classical mechanics",
        "Quantum mechanics",
        "statistical mechanics",
        "theoretical physics",
        "thermodynamics",
        "electromagnetism",
    ],
)
async def test_physics_topics_are_physics_and_science_not_mechanical(db_with_fixture, skill):
    [s] = await normalise_skills([skill], db_with_fixture, llm=None)
    assert s.element_ids == ["2.A.1.f", "2.C.4.b"] and s.matched


@pytest.mark.parametrize(
    "skill",
    [
        "Linear algebra",
        "calculus",
        "probability",
        "differential equations",
        "optimisation",
        "optimization",
        "Statistics",
    ],
)
async def test_maths_topics_are_the_maths_skill_and_knowledge(db_with_fixture, skill):
    [s] = await normalise_skills([skill], db_with_fixture, llm=None)
    assert s.element_ids == ["2.A.1.e", "2.C.4.a"] and s.tech_examples == []


@pytest.mark.parametrize(
    "skill", ["Experiment design", "experimental design", "research design", "survey design"]
)
async def test_research_design_is_science_not_technology_design(db_with_fixture, skill):
    [s] = await normalise_skills([skill], db_with_fixture, llm=None)
    assert s.element_ids == ["2.A.1.f"] and s.matched


@pytest.mark.parametrize("skill", ["Cognitive psychology", "social psychology"])
async def test_psychology_topics_are_psychology_knowledge(db_with_fixture, skill):
    [s] = await normalise_skills([skill], db_with_fixture, llm=None)
    assert s.element_ids == ["2.C.4.e"] and s.matched


def test_alias_element_ids_exist_in_the_full_snapshot():
    import gzip
    from pathlib import Path

    from app.engine.tech_map import SKILL_ALIASES

    full = Path(__file__).resolve().parents[2] / "data" / "onet" / "onet_snapshot.json.gz"
    with gzip.open(full, "rt", encoding="utf-8") as f:
        names = {e["id"]: e["name"] for e in json.load(f)["elements"]}
    used = {i for a in SKILL_ALIASES.values() for i in a.elements}
    assert used <= set(names), used - set(names)
    assert names["2.C.4.e"] == "Psychology" and names["2.C.4.b"] == "Physics"
    assert names["2.A.1.e"] == "Mathematics" and names["2.A.1.f"] == "Science"


# ---- degenerate batches (v2.3.2): one answer copied onto unrelated skills

_COPIED = ["2.B.3.e", "2.B.3.k", "2.B.3.l", "2.B.3.m"]
# The skills the live result 1fc6d825 gave that one answer, reworded so no alias or tool
# name settles them before the model is asked.
_LIVE = [f"vague skill {i}" for i in range(10)]


class ScriptedLlm:
    """Answers each call from `answer(skill names)`, and records the names it was asked."""

    def __init__(self, answer):
        self.answer = answer
        self.asked: list[list[str]] = []

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        names = [
            line.split(": ", 1)[1]
            for line in messages[-1]["content"].splitlines()
            if line.startswith("Skill ")
        ]
        self.asked.append(names)
        picked = self.answer(names)
        return json.dumps({"skills": {str(n): ids for n, ids in enumerate(picked, start=1)}})


async def test_a_copied_answer_is_retried_in_chunks_of_five(db_with_fixture):
    def answer(names):
        if len(names) > 5:
            return [_COPIED for _ in names]
        return [[eid] for eid in _COPIED[: len(names)]] + [[]] * (len(names) - 4)

    llm = ScriptedLlm(answer)
    out = await normalise_skills(_LIVE, db_with_fixture, llm)
    assert [len(names) for names in llm.asked] == [10, 5, 5]
    assert not any(n.degraded for n in out)
    assert out[0].element_ids == ["2.B.3.e"]
    assert all(n.element_ids != _COPIED for n in out)


async def test_skills_still_copied_are_asked_one_at_a_time_and_believed(db_with_fixture):
    llm = ScriptedLlm(lambda names: [_COPIED for _ in names])
    out = await normalise_skills(_LIVE[:5], db_with_fixture, llm)
    assert [len(names) for names in llm.asked] == [5, 5, 1, 1, 1, 1, 1]
    assert all(n.matched and n.element_ids == _COPIED and not n.degraded for n in out)


async def test_at_most_six_skills_are_asked_alone_and_the_rest_are_unsure(db_with_fixture):
    llm = ScriptedLlm(lambda names: [_COPIED for _ in names])
    out = await normalise_skills(_LIVE, db_with_fixture, llm)
    assert [len(names) for names in llm.asked] == [10, 5, 5] + [1] * 6
    assert [n.matched for n in out] == [True] * 6 + [False] * 4
    assert [n.degraded for n in out] == [False] * 6 + [True] * 4
    assert [n.unsure for n in out] == [False] * 6 + [True] * 4


async def test_a_failed_single_call_is_degraded_but_not_unsure(db_with_fixture):
    def answer(names):
        if names == [_LIVE[1]]:
            raise RuntimeError("rate limited")
        return [_COPIED for _ in names]

    out = await normalise_skills(_LIVE[:3], db_with_fixture, ScriptedLlm(answer))
    assert [n.degraded for n in out] == [False, True, False]
    assert not any(n.unsure for n in out)


async def test_a_copy_spread_thinly_over_the_chunks_is_asked_alone(db_with_fixture):
    def answer(names):
        if len(names) > 5:
            return [_COPIED for _ in names]
        if len(names) == 5:
            return [_COPIED, _COPIED, [], [], []]
        return [["2.B.3.e"]]

    llm = ScriptedLlm(answer)
    out = await normalise_skills(_LIVE, db_with_fixture, llm)
    assert [len(names) for names in llm.asked] == [10, 5, 5, 1, 1, 1, 1]
    assert not any(n.degraded for n in out)
    assert [i for i, n in enumerate(out) if n.element_ids == ["2.B.3.e"]] == [0, 1, 5, 6]


async def test_two_skills_sharing_an_answer_and_empty_answers_are_not_degenerate(db_with_fixture):
    llm = ScriptedLlm(lambda names: [_COPIED, _COPIED] + [[]] * (len(names) - 2))
    out = await normalise_skills(_LIVE, db_with_fixture, llm)
    assert len(llm.asked) == 1 and not any(n.degraded for n in out)
    assert out[0].matched and out[1].matched


async def test_the_same_skill_written_three_ways_is_not_degenerate(db_with_fixture):
    llm = ScriptedLlm(lambda names: [_COPIED for _ in names])
    out = await normalise_skills(
        ["Welding art", "welding art", "WELDING ART"], db_with_fixture, llm
    )
    assert len(llm.asked) == 1 and all(n.element_ids == _COPIED for n in out)


async def test_a_failed_chunk_leaves_only_its_skills_degraded(db_with_fixture):
    def answer(names):
        if len(names) > 5:
            return [_COPIED for _ in names]
        if names[0] == _LIVE[5]:
            raise RuntimeError("rate limited")
        return [["2.B.3.e"]] + [[]] * (len(names) - 1)

    out = await normalise_skills(_LIVE, db_with_fixture, ScriptedLlm(answer))
    assert [n.degraded for n in out] == [False] * 5 + [True] * 5
    assert not any(n.unsure for n in out)
    assert out[0].matched


# ---- a tool named inside a phrase


async def test_a_tool_named_inside_a_phrase_matches_without_the_llm(db_with_fixture):
    [python, sql] = await normalise_skills(["Python scripts", "SQL queries"], db_with_fixture, None)
    assert python.tech_examples == ["Python"] and "2.B.3.e" in python.element_ids
    assert sql.tech_examples == ["Structured query language SQL"]


@pytest.mark.parametrize("phrase", ["python habitats", "Pythonic style", "R and D budgets"])
async def test_only_exact_tool_names_match_inside_a_phrase(db_with_fixture, phrase):
    [n] = await normalise_skills([phrase], db_with_fixture, None)
    assert n.tech_examples == []


# ---- v2.3.2 aliases


@pytest.mark.parametrize(
    "skill, expected",
    [
        ("First Aid", {"2.C.5.a", "2.B.1.f"}),
        ("CPR", {"2.C.5.a", "2.B.1.f"}),
        ("First Aid and CPR certified", {"2.C.5.a", "2.B.1.f"}),
        ("exercise technique", {"2.B.1.e", "2.C.6"}),
        ("strength conditioning", {"2.B.1.e", "2.C.6"}),
        ("strength conditioning programmes", {"2.B.1.e", "2.C.6"}),
        ("Certified Personal Trainer", {"2.B.1.e", "2.B.1.f", "2.C.1.e", "2.C.6"}),
        ("cataloguing", {"2.C.1.b"}),
        ("catalogued", {"2.C.1.b"}),
        ("A/B testing", {"2.A.1.e", "2.A.1.f"}),
        ("A/B test design", {"2.A.1.e", "2.A.1.f"}),
        ("dataset cleaning", {"2.C.3.a", "2.C.4.a"}),
        ("transformer models", {"2.B.3.e", "2.C.3.a", "2.C.4.a"}),
    ],
)
async def test_live_test_skills_have_curated_matches(db_with_fixture, skill, expected):
    [n] = await normalise_skills([skill], db_with_fixture, None)
    assert expected <= set(n.element_ids)
    assert not {"2.B.3.k", "2.B.3.l"} & set(n.element_ids)


@pytest.mark.parametrize(
    "skill, expected",
    [
        ("coaching", {"2.B.1.e", "2.C.6"}),
        ("Teaching", {"2.B.1.e", "2.C.6"}),
        ("customer service", {"2.B.1.f", "2.C.1.e"}),
        ("group instruction", {"2.B.1.e", "2.C.6"}),
        ("group class instruction", {"2.B.1.e", "2.C.6"}),
        ("group classes", {"2.B.1.e", "2.C.6"}),
        ("information retrieval", {"2.C.1.b"}),
        ("strength program planning", {"2.B.1.e", "2.C.6"}),
        ("strength programme planning", {"2.B.1.e", "2.C.6"}),
        ("exercise program planning", {"2.B.1.e", "2.C.6"}),
        ("exercise programme planning", {"2.B.1.e", "2.C.6"}),
        ("exercise programming", {"2.B.1.e", "2.C.6"}),
        ("exercise technique teaching", {"2.B.1.e", "2.C.6"}),
    ],
)
async def test_people_and_trainer_skills_need_no_model(db_with_fixture, skill, expected):
    [n] = await normalise_skills([skill], db_with_fixture, None)
    assert expected <= set(n.element_ids)


@pytest.mark.parametrize("count, budget", [(1, 1000), (3, 1000), (10, 1300), (40, 4000)])
async def test_small_calls_have_room_for_the_models_reasoning(db_with_fixture, count, budget):
    """gpt-oss spent 1,429 completion tokens on a three-skill call, mostly reasoning; the
    client adds 1,024 to this budget, so the old 460 left almost nothing over."""
    budgets = []

    class Llm:
        async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
            budgets.append(max_tokens)
            return json.dumps({"skills": {}})

    await normalise_skills([f"vague skill {i}" for i in range(count)], db_with_fixture, Llm())
    assert budgets == [budget]


async def test_matlab_is_matlab_and_not_a_look_alike(db_with_fixture):
    [s] = await normalise_skills(["MATLAB"], db_with_fixture, llm=None)
    assert s.tech_examples == ["The MathWorks MATLAB"] and s.matched
