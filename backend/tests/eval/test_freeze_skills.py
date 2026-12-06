import json

import pytest

from app.engine.pipeline import run_pipeline
from app.llm.client import GroqError
from eval.freeze_skills import (
    FreezeError,
    FrozenError,
    RecordingLlm,
    check_frozen,
    collect_skills,
    freeze,
    load_frozen,
    previous_for,
    write_frozen,
)
from eval.run_eval import load_personas, run_persona

PERSONAS = """
personas:
  - id: p1
    summary: A person.
    profile:
      skills: [Python, Machine learning, Roblox scripting]
      riasec_direct: {R: 2, I: 7, A: 6, S: 3, E: 2, C: 4}
      work_styles: {"1.D.1.a": 5}
      education_level: diploma
    expect_strong_any: ["15-2051.00"]
    nonsense: ["35-2014.00"]
  - id: p2
    summary: Another.
    profile:
      skills: [Python, Statistics]
      riasec_direct: {R: 2, I: 7, A: 6, S: 3, E: 2, C: 4}
      work_styles: {}
      education_level: diploma
    expect_strong_any: ["15-2051.00"]
    nonsense: ["35-2014.00"]
"""


def _personas(tmp_path):
    f = tmp_path / "personas.yaml"
    f.write_text(PERSONAS, encoding="utf-8")
    return load_personas(f)


class Fake:
    def __init__(self, script):
        self.script = list(script)  # each: str to return, or an Exception to raise
        self.calls = 0

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        self.calls += 1
        step = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(step, Exception):
            raise step
        return step


async def _no_sleep(_):
    return None


def test_collect_skills_is_distinct_and_sorted(tmp_path):
    assert collect_skills(_personas(tmp_path)) == [
        "Machine learning",
        "Python",
        "Roblox scripting",
        "Statistics",
    ]


# ---- recording wrapper


async def test_recording_llm_records_exceptions_and_reraises():
    rec = RecordingLlm(Fake([GroqError(429, "slow down")]))
    with pytest.raises(GroqError):
        await rec.complete([], max_tokens=1, temperature=0)
    assert [e.status_code for e in rec.errors] == [429]


async def test_recording_llm_flags_a_reply_that_is_not_the_expected_json():
    rec = RecordingLlm(Fake(["not json"]))
    assert await rec.complete([], max_tokens=1, temperature=0) == "not json"
    assert len(rec.errors) == 1
    ok = RecordingLlm(Fake(['{"skills": {"1": []}}']))
    await ok.complete([], max_tokens=1, temperature=0)
    assert ok.errors == []
    old_shape = RecordingLlm(Fake(['{"ids": []}']))
    await old_shape.complete([], max_tokens=1, temperature=0)
    assert len(old_shape.errors) == 1, "the batched matcher replies with per-skill lists"


async def test_freeze_keeps_its_own_retry_policy_and_the_file_format(db_with_fixture):
    llm = Fake([GroqError(500, "down")])
    with pytest.raises(FreezeError):
        await freeze(["Roblox scripting"], db_with_fixture, llm, sleep=_no_sleep)
    assert llm.calls == 1, "the matcher's own retry is off while freezing"
    out = await freeze(
        ["Roblox scripting"], db_with_fixture, Fake(['{"skills": {"1": []}}']), sleep=_no_sleep
    )
    assert set(out["Roblox scripting"]) == {"raw", "element_ids", "tech_examples", "matched"}


# ---- freeze


async def test_freeze_stores_every_skill_and_distinguishes_no_match(db_with_fixture, tmp_path):
    llm = Fake(['{"skills": {"1": []}}'])  # "no match" is a legitimate answer
    out = await freeze(collect_skills(_personas(tmp_path)), db_with_fixture, llm, sleep=_no_sleep)
    assert set(out) == {"Machine learning", "Python", "Roblox scripting", "Statistics"}
    assert (
        out["Machine learning"]["matched"]
        and "TensorFlow" in out["Machine learning"]["tech_examples"]
    )
    assert out["Roblox scripting"] == {
        "raw": "Roblox scripting",
        "element_ids": [],
        "tech_examples": [],
        "matched": False,
    }


async def test_freeze_retries_a_429_for_the_same_skill(db_with_fixture):
    sleeps = []

    async def sleep(s):
        sleeps.append(s)

    llm = Fake([GroqError(429, "rl"), GroqError(429, "rl"), '{"skills": {"1": ["tech:Python"]}}'])
    out = await freeze(["pyth"], db_with_fixture, llm, sleep=sleep, pause=20)
    assert out["pyth"]["tech_examples"] == ["Python"]
    assert sleeps == [20, 20] and llm.calls == 3


async def test_freeze_fails_when_429_persists(db_with_fixture):
    llm = Fake([GroqError(429, "rl")])
    with pytest.raises(FreezeError, match="Roblox scripting"):
        await freeze(["Roblox scripting"], db_with_fixture, llm, sleep=_no_sleep, retries=3)
    assert llm.calls == 4


@pytest.mark.parametrize("step", [GroqError(500, "down"), TimeoutError(), "not json"])
async def test_freeze_raises_on_llm_error_instead_of_an_unmatched_entry(db_with_fixture, step):
    with pytest.raises(FreezeError, match="Roblox scripting"):
        await freeze(["Roblox scripting"], db_with_fixture, Fake([step]), sleep=_no_sleep)


async def test_failed_freeze_writes_nothing(db_with_fixture, tmp_path):
    path = tmp_path / "normalised_skills.json"
    with pytest.raises(FreezeError):
        await freeze(["Roblox scripting"], db_with_fixture, Fake([GroqError(500, "x")]))
    assert not path.exists()


# ---- file


def _frozen_file(tmp_path, skills, release="31.0"):
    path = tmp_path / "normalised_skills.json"
    write_frozen(path, release=release, model="m", frozen_at="2026-12-06", skills=skills)
    return path


def test_write_is_stable_and_sorted(tmp_path):
    skills = {
        "b": {"raw": "b", "element_ids": [], "tech_examples": [], "matched": False},
        "a": {"raw": "a", "element_ids": ["2.B.3.e"], "tech_examples": [], "matched": True},
    }
    path = _frozen_file(tmp_path, skills)
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n") and list(json.loads(text)["skills"]) == ["a", "b"]
    again = _frozen_file(tmp_path, dict(reversed(skills.items())))
    assert again.read_text(encoding="utf-8") == text
    f = load_frozen(path)
    assert (f.release, f.frozen_at, f.model) == ("31.0", "2026-12-06", "m")


def test_load_frozen_missing_file_says_to_freeze(tmp_path):
    with pytest.raises(FrozenError, match="--freeze"):
        load_frozen(tmp_path / "nope.json")


def test_check_frozen_names_missing_skills(tmp_path):
    personas = _personas(tmp_path)
    skills = {"Python": {"raw": "Python", "element_ids": [], "tech_examples": [], "matched": False}}
    f = load_frozen(_frozen_file(tmp_path, skills))
    with pytest.raises(FrozenError, match="Statistics") as exc:
        check_frozen(f, "31.0", personas)
    assert "--freeze" in str(exc.value)


def test_check_frozen_release_mismatch(tmp_path):
    personas = _personas(tmp_path)
    skills = {
        s: {"raw": s, "element_ids": [], "tech_examples": [], "matched": False}
        for s in collect_skills(personas)
    }
    f = load_frozen(_frozen_file(tmp_path, skills, release="30.0"))
    with pytest.raises(FrozenError, match="30.0.*31.0|31.0.*30.0"):
        check_frozen(f, "31.0", personas)
    check_frozen(f, "30.0", personas)  # matching release passes


# ---- run_persona with a frozen file


async def test_run_persona_with_frozen_equals_direct_pipeline_with_previous(
    db_with_fixture, tmp_path
):
    from types import SimpleNamespace

    from app.engine.interests import riasec_from_direct

    personas = _personas(tmp_path)
    [p] = [x for x in personas if x.id == "p1"]
    skills = await freeze(
        collect_skills(personas), db_with_fixture, Fake(['{"skills": {"1": []}}']), sleep=_no_sleep
    )
    f = load_frozen(_frozen_file(tmp_path, skills))

    ev = await run_persona(p, db_with_fixture, frozen=f)

    prof = p.profile
    row = SimpleNamespace(
        skills=list(prof.skills),
        riasec=riasec_from_direct(prof.riasec_direct or {}),
        work_styles=dict(prof.work_styles),
        education_level=prof.education_level,
    )
    direct = await run_pipeline(row, db_with_fixture, None, [], previous=previous_for(p, f))
    assert {c.code: (c.tier, c.fit) for c in ev.careers} == {
        c.code: (c.tier, c.fit) for c in direct.careers if c.tier and not c.dismissed
    }
    assert [s.raw for s in ev.skills] == ["Python", "Machine learning", "Roblox scripting"]
    ml = next(s for s in ev.skills if s.raw == "Machine learning")
    assert ml.matched and "TensorFlow" in ml.tech_examples
    assert next(s for s in ev.skills if s.raw == "Roblox scripting").matched is False


@pytest.mark.parametrize("bad", ["", "not json", '{"skills": {"1": "x"}}', '{"ids": []}'])
async def test_freeze_retries_an_unusable_reply_once(db_with_fixture, bad):
    sleeps = []

    async def sleep(s):
        sleeps.append(s)

    llm = Fake([bad, '{"skills": {"1": ["tech:Python"]}}'])
    out = await freeze(["pyth"], db_with_fixture, llm, sleep=sleep, pause=20)
    assert out["pyth"]["tech_examples"] == ["Python"] and llm.calls == 2
    assert len(sleeps) == 1 and sleeps[0] < 20


async def test_freeze_aborts_when_the_reply_stays_unusable(db_with_fixture):
    llm = Fake(["not json"])
    with pytest.raises(FreezeError, match="pyth"):
        await freeze(["pyth"], db_with_fixture, llm, sleep=_no_sleep)
    assert llm.calls == 2


def test_check_frozen_without_release_only_checks_skills(tmp_path):
    personas = _personas(tmp_path)
    f = load_frozen(_frozen_file(tmp_path, {}, release="30.0"))
    with pytest.raises(FrozenError, match="Python"):
        check_frozen(f, None, personas)
