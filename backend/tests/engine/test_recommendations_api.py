"""Recommendations v2 over the HTTP API, on the 30-occupation fixture. No network: course
search is faked and the LLM is either absent or a counting fake."""

import uuid

import pytest
from httpx import AsyncClient

from app.config import settings
from app.engine import config as engine_config
from app.engine import evidence
from app.limiter import limiter
from app.services.courses.schemas import Course

STYLE_IDS = [
    "1.D.1.a",
    "1.D.1.c",
    "1.D.1.d",
    "1.D.1.i",
    "1.D.2.c",
    "1.D.2.d",
    "1.D.2.e",
    "1.D.2.f",
]
PROFILE = {
    "skills": ["Python", "statistics", "computers", "analysis", "writing reports"],
    "education_level": "bachelors",
    "riasec_direct": {"R": 2, "I": 7, "A": 3, "S": 2, "E": 3, "C": 6},
    "work_styles": dict.fromkeys(STYLE_IDS, 4),
}


class CountingLlm:
    """Words every explanation with a fixed, evidence-free sentence; counts those calls."""

    def __init__(self) -> None:
        self.explanations = 0

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        if json_mode:  # skill normalisation
            return '{"ids": []}'
        self.explanations += 1
        return "A reasonable match for your background."


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture(autouse=True)
def _strong_tier_exists(monkeypatch):
    """The 30-occupation fixture clears no strong threshold at the starting config. Lower the
    bar for these tests only (config.py is untouched) so that seven careers are strong-eligible:
    the cap of three then leaves three more to take over once those are steered away."""
    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.0)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.9)


@pytest.fixture
def course_calls(monkeypatch) -> list[str]:
    calls: list[str] = []

    async def fake_get_courses(*, query_key, career_name, gap_skills, db):
        calls.append(query_key)
        return [
            Course(
                title=f"{gap_skills[0]} basics",
                url="https://example.com/c",
                provider="youtube",
                channel="Example",
                description="d",
                relevance_score=0.9,
                rationale="r",
                duration_minutes=30,
            )
        ]

    monkeypatch.setattr(evidence, "get_courses", fake_get_courses)
    return calls


@pytest.fixture
def no_llm(monkeypatch):
    monkeypatch.setattr("app.routers.recommendations.llm_or_none", lambda: None)


@pytest.fixture
def counting_llm(monkeypatch) -> CountingLlm:
    llm = CountingLlm()
    monkeypatch.setattr("app.routers.recommendations.llm_or_none", lambda: llm)
    return llm


@pytest.fixture
async def profile_id(client: AsyncClient, db_with_fixture) -> str:
    resp = await client.post("/api/profiles", json=PROFILE)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _create(client: AsyncClient, profile_id: str, **extra) -> dict:
    resp = await client.post("/api/recommendations", json={"profile_id": profile_id, **extra})
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _steer(client: AsyncClient, rec_id: str, code: str, action: str):
    return await client.post(
        f"/api/recommendations/{rec_id}/steer", json={"code": code, "action": action}
    )


def _by_code(result: dict) -> dict[str, dict]:
    return {c["code"]: c for c in result["careers"]}


def _strong(result: dict) -> list[dict]:
    return [c for c in result["careers"] if c["tier"] == "strong"]


async def test_recommendation_without_groq_uses_templates(
    client: AsyncClient, profile_id, course_calls, monkeypatch
):
    monkeypatch.setattr(settings, "groq_api_key", "")
    rec = await _create(client, profile_id)
    body = rec["result"]
    assert body["careers"] and all(c["explanation_source"] == "template" for c in body["careers"])
    assert rec["model_used"] == "onet-engine"


async def test_create_returns_the_v2_results(client: AsyncClient, profile_id, course_calls, no_llm):
    rec = await _create(client, profile_id)
    result = rec["result"]
    assert result["version"] == 2
    assert result["release"] == "31.0"
    assert set(result) == {"version", "release", "careers", "constellations", "unmatched_skills"}
    assert isinstance(result["unmatched_skills"], list)
    assert _strong(result), "the strong tier must not be empty for these tests"

    for c in result["careers"]:
        assert set(c) == {
            "code", "title", "family", "tier", "fit", "components", "confidence", "ring",
            "angle", "evidence", "explanation", "explanation_source", "dismissed", "path",
        }  # fmt: skip
        assert c["dismissed"] is False and c["tier"] in {"strong", "stretch", "wildcard"}
        assert c["explanation"]
        # Paths are built for the strong tier only.
        assert (c["path"] is not None) == (c["tier"] == "strong")
    assert all(len(c["path"]) <= 5 for c in _strong(result))
    assert course_calls


async def test_same_profile_gives_identical_results(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    first = await _create(client, profile_id, refresh=True)
    second = await _create(client, profile_id, refresh=True)
    assert first["id"] != second["id"]
    assert first["result"] == second["result"]


async def test_create_is_cached_unless_refreshed(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    first = await _create(client, profile_id)
    assert (await _create(client, profile_id))["id"] == first["id"]
    assert (await _create(client, profile_id, refresh=True))["id"] != first["id"]


async def test_model_used_names_the_extraction_model_when_an_llm_is_used(
    client: AsyncClient, profile_id, course_calls, counting_llm
):
    rec = await _create(client, profile_id)
    assert rec["model_used"] == f"onet-engine+{settings.groq_model_extraction}"
    assert all(c["explanation_source"] == "llm" for c in rec["result"]["careers"])


async def test_profile_not_found_is_404(client: AsyncClient, db_with_fixture, no_llm):
    resp = await client.post("/api/recommendations", json={"profile_id": str(uuid.uuid4())})
    assert resp.status_code == 404


async def test_no_onet_data_is_a_409(client: AsyncClient, session_factory, no_llm):
    # session_factory leaves the O*NET tables empty; seed a work style set so a profile exists.
    from sqlalchemy import text

    async with session_factory() as s:
        await s.execute(
            text("INSERT INTO onet_work_styles (id, name) VALUES (:i, :n)"),
            [{"i": i, "n": f"Style {i}"} for i in STYLE_IDS],
        )
        await s.commit()
    created = await client.post("/api/profiles", json=PROFILE)
    assert created.status_code == 201, created.text
    resp = await client.post("/api/recommendations", json={"profile_id": created.json()["id"]})
    assert resp.status_code == 409


async def test_steering_every_strong_career_away_shows_the_next_best(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    strong_codes = [c["code"] for c in _strong(rec["result"])]
    assert strong_codes
    before = _by_code(rec["result"])

    for code in strong_codes:
        resp = await _steer(client, rec["id"], code, "less")
        assert resp.status_code == 200, resp.text
    after = resp.json()["result"]
    careers = _by_code(after)

    # Nothing disappears: every dismissed career is still returned, untiered, with its
    # evidence and explanation kept and its position as stored.
    for code in strong_codes:
        c = careers[code]
        assert c["dismissed"] is True and c["tier"] is None and c["path"] is None
        assert c["evidence"] == before[code]["evidence"]
        assert c["explanation"] == before[code]["explanation"]
        assert (c["ring"], c["angle"]) == (0.0, 0.0)
    # The next best strong careers have taken their place.
    assert any(c["tier"] == "strong" for c in after["careers"])
    assert all(c["code"] not in strong_codes for c in _strong(after))


async def test_restore_brings_a_career_back_into_tiering(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    code = _strong(rec["result"])[0]["code"]
    dismissed = (await _steer(client, rec["id"], code, "less")).json()["result"]
    assert _by_code(dismissed)[code]["dismissed"] is True
    restored = (await _steer(client, rec["id"], code, "restore")).json()["result"]
    c = _by_code(restored)[code]
    assert c["dismissed"] is False and c["tier"] is not None


async def test_steer_is_stored_and_replayed(client: AsyncClient, profile_id, course_calls, no_llm):
    rec = await _create(client, profile_id)
    code = _strong(rec["result"])[0]["code"]
    steered = (await _steer(client, rec["id"], code, "more")).json()
    fetched = (await client.get(f"/api/recommendations/{rec['id']}")).json()
    assert fetched["result"] == steered["result"]
    assert _by_code(steered["result"])[code]["fit"] >= _by_code(rec["result"])[code]["fit"]


async def test_steer_unknown_code_is_422(client: AsyncClient, profile_id, course_calls, no_llm):
    rec = await _create(client, profile_id)
    outside = next(c for c in ("11-1011.00", "99-9999.00") if c not in _by_code(rec["result"]))
    resp = await _steer(client, rec["id"], outside, "less")
    assert resp.status_code == 422


async def test_steer_rejects_a_bad_action(client: AsyncClient, profile_id, course_calls, no_llm):
    rec = await _create(client, profile_id)
    code = rec["result"]["careers"][0]["code"]
    assert (await _steer(client, rec["id"], code, "sideways")).status_code == 422


async def test_steer_unknown_recommendation_is_404(client: AsyncClient, db_with_fixture, no_llm):
    resp = await _steer(client, str(uuid.uuid4()), "15-2051.00", "less")
    assert resp.status_code == 404


async def test_steering_only_explains_and_paths_careers_that_are_new(
    client: AsyncClient, profile_id, course_calls, counting_llm
):
    rec = await _create(client, profile_id)
    current = rec["result"]
    assert counting_llm.explanations == len(current["careers"]) > 0
    code = _strong(current)[0]["code"]

    brought_in = 0
    for action in ("more", "less", "restore"):
        explained, paths = counting_llm.explanations, len(course_calls)
        after = (await _steer(client, rec["id"], code, action)).json()["result"]

        known = {c["code"]: c for c in current["careers"]}
        new = [c for c in after["careers"] if c["code"] not in known]
        # Explanations are reused by code: only careers new to the results are explained.
        assert counting_llm.explanations == explained + len(new)
        brought_in += len(new)
        for c in after["careers"]:
            if c["code"] in known:
                assert c["explanation"] == known[c["code"]]["explanation"]
        # Paths are reused by code too: only strong careers without a path get one built.
        unpathed = [
            c
            for c in after["careers"]
            if c["tier"] == "strong" and known.get(c["code"], {}).get("path") is None
        ]
        assert len(course_calls) - paths == sum(len(c["path"]) for c in unpathed)
        for c in after["careers"]:
            if c["tier"] == "strong" and known.get(c["code"], {}).get("path") is not None:
                assert c["path"] == known[c["code"]]["path"]
        current = after
    assert brought_in > 0, "the test must see careers newly entering the results"


async def test_path_endpoint_builds_a_path_on_demand(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    careers = _by_code(rec["result"])
    other = next(c for c in rec["result"]["careers"] if c["tier"] != "strong")
    assert other["path"] is None and other["evidence"]["gaps"]

    resp = await client.get(f"/api/recommendations/{rec['id']}/careers/{other['code']}/path")
    assert resp.status_code == 200, resp.text
    steps = resp.json()
    assert len(steps) == min(5, len(other["evidence"]["gaps"]))
    assert [s["gap"]["element_id"] for s in steps] == [
        g["element_id"] for g in other["evidence"]["gaps"][:5]
    ]
    assert all(s["minutes"] == 30 for s in steps)

    strong = _strong(rec["result"])[0]
    resp = await client.get(f"/api/recommendations/{rec['id']}/careers/{strong['code']}/path")
    assert resp.json() == careers[strong["code"]]["path"]


async def test_path_endpoint_404s_for_a_code_not_in_the_results(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    outside = next(c for c in ("11-1011.00", "99-9999.00") if c not in _by_code(rec["result"]))
    resp = await client.get(f"/api/recommendations/{rec['id']}/careers/{outside}/path")
    assert resp.status_code == 404
    resp = await client.get(f"/api/recommendations/{uuid.uuid4()}/careers/15-2051.00/path")
    assert resp.status_code == 404


async def test_share_and_public_carry_the_v2_result(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    shared = await client.post(f"/api/recommendations/{rec['id']}/share")
    assert shared.status_code == 200 and shared.json()["result"]["version"] == 2
    public = await client.get(f"/api/recommendations/{rec['id']}/public")
    assert public.status_code == 200
    assert public.json()["result"] == rec["result"]
    assert "profile_id" not in public.json()
