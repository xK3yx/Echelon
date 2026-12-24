"""Recommendations v2 over the HTTP API, on the 30-occupation fixture. No network: course
search is faked and the LLM is either absent or a counting fake."""

import asyncio
import uuid

import pytest
from httpx import AsyncClient

from app.config import settings
from app.engine import config as engine_config
from app.engine import evidence
from app.limiter import limiter
from app.schemas.engine import CareerResult, ReserveEntry
from app.services.courses.aggregator import CourseFetch
from app.services.courses.schemas import Course
from tests.conftest import PROFILE, STYLE_IDS  # noqa: F401
from tests.explaining import answer_all, is_explanation, sent_careers
from tests.ranking import each

pytestmark = pytest.mark.usefixtures("basic_gaps")


class CountingLlm:
    """Words every explanation with a fixed, evidence-free sentence; counts the careers."""

    def __init__(self) -> None:
        self.explanations = 0
        self.normalisations = 0
        self.titles: list[str] = []  # every career sent to be explained, in order

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        if not is_explanation(messages):  # skill normalisation
            self.normalisations += 1
            return '{"skills": {}}'
        careers = sent_careers(messages[-1]["content"])
        self.explanations += len(careers)
        self.titles.extend(c["career"] for c in careers.values())
        return answer_all(messages, "A reasonable match for your background.")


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

    async def fake_fetch_courses(*, query_key, topic, phrase, db, teachers):
        calls.append(query_key)
        return CourseFetch(
            [
                Course(
                    title=f"{topic} basics",
                    url=f"https://example.com/{query_key}",
                    provider="youtube",
                    channel="Example",
                    description="d",
                    relevance_score=0.9,
                    rationale="r",
                    duration_minutes=30,
                )
            ],
            False,
        )

    monkeypatch.setattr(evidence, "fetch_many", each(fake_fetch_courses))
    return calls


@pytest.fixture
def no_llm(monkeypatch):
    monkeypatch.setattr("app.budget.llm_or_none", lambda: None)


@pytest.fixture
def counting_llm(monkeypatch) -> CountingLlm:
    llm = CountingLlm()
    monkeypatch.setattr("app.budget.llm_or_none", lambda: llm)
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
    assert set(result) == {
        "version",
        "release",
        "careers",
        "constellations",
        "unmatched_skills",
        "normalised_skills",
        "profile_hints",
        "reserve_index",
        "normalisation_degraded",
    }
    assert result["normalisation_degraded"] is False
    assert isinstance(result["unmatched_skills"], list)
    assert _strong(result), "the strong tier must not be empty for these tests"

    for c in result["careers"]:
        assert set(c) == {
            "code", "title", "family", "tier", "fit", "components", "confidence", "ring",
            "angle", "evidence", "explanation", "explanation_source", "dismissed", "path",
            "reserve", "routes_open", "routes_reason", "entry", "entry_reason",
        }  # fmt: skip
        assert c["dismissed"] is False
        assert (c["tier"] in {"strong", "stretch", "wildcard"}) != (c["reserve"] is not None)
        assert c["explanation"]
        # Paths are never built while creating: they are fetched on demand.
        assert c["path"] is None
    assert course_calls == []
    assert [set(n) for n in result["normalised_skills"]] == [
        {"raw", "element_ids", "tech_examples", "matched", "degraded", "unsure"}
    ] * len(PROFILE["skills"])


async def test_a_rich_profile_gets_no_hints_and_a_sparse_one_gets_both(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rich = (await _create(client, profile_id))["result"]
    assert rich["profile_hints"] == []

    sparse_body = {
        **PROFILE,
        "skills": ["Python"],
        "riasec_direct": dict.fromkeys("RIASEC", 4),
    }
    resp = await client.post("/api/profiles", json=sparse_body)
    assert resp.status_code == 201, resp.text
    sparse = (await _create(client, resp.json()["id"]))["result"]
    assert sparse["profile_hints"] == ["few_skills", "flat_interests"]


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
    careers = rec["result"]["careers"]
    assert all(c["explanation_source"] == "llm" for c in careers if not c["reserve"])
    assert all(c["explanation_source"] == "template" for c in careers if c["reserve"])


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


async def test_steering_only_explains_careers_that_are_new_and_never_renormalises(
    client: AsyncClient, profile_id, course_calls, counting_llm
):
    rec = await _create(client, profile_id)
    current = rec["result"]
    shown = [c for c in current["careers"] if not c["reserve"]]
    assert counting_llm.explanations == len(shown) > 0
    assert counting_llm.normalisations > 0, "some fixture skills must need the LLM"
    normalisations = counting_llm.normalisations
    code = _strong(current)[0]["code"]

    brought_in = 0
    for action in ("more", "less", "restore"):
        explained = counting_llm.explanations
        after = (await _steer(client, rec["id"], code, action)).json()["result"]

        known = {c["code"]: c for c in current["careers"]}
        # A reserve career moving into the shown results counts as new: it is explained afresh.
        new = [
            c
            for c in after["careers"]
            if not c["reserve"] and (c["code"] not in known or known[c["code"]]["reserve"])
        ]
        # Explanations are reused by code: only careers new to the results are explained.
        assert counting_llm.explanations == explained + len(new)
        brought_in += len(new)
        for c in after["careers"]:
            if c["code"] in known and bool(c["reserve"]) == bool(known[c["code"]]["reserve"]):
                assert c["explanation"] == known[c["code"]]["explanation"]
                assert c["evidence"] == known[c["code"]]["evidence"]
        # Normalisation is stored at create and never repeated.
        assert counting_llm.normalisations == normalisations
        assert after["normalised_skills"] == rec["result"]["normalised_skills"]
        assert course_calls == []
        current = after
    assert brought_in > 0, "the test must see careers newly entering the results"


async def test_path_endpoint_builds_on_demand_and_persists_it(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    target = _strong(rec["result"])[0]
    assert target["path"] is None and target["evidence"]["gaps"]
    url = f"/api/recommendations/{rec['id']}/careers/{target['code']}/path"

    resp = await client.get(url)
    assert resp.status_code == 200, resp.text
    steps = resp.json()
    assert len(steps) == min(5, len(target["evidence"]["gaps"]))
    assert [s["gap"]["element_id"] for s in steps] == [
        g["element_id"] for g in target["evidence"]["gaps"][:5]
    ]
    assert all(s["minutes"] == 30 for s in steps)
    built = len(course_calls)
    assert built == len(steps)

    # Persisted into that career's entry; a second read reuses it.
    stored = _by_code((await client.get(f"/api/recommendations/{rec['id']}")).json()["result"])
    assert stored[target["code"]]["path"] == steps
    assert all(c["path"] is None for k, c in stored.items() if k != target["code"])
    assert (await client.get(url)).json() == steps
    assert len(course_calls) == built

    # Steering keeps already-built paths by code.
    after = (await _steer(client, rec["id"], target["code"], "more")).json()["result"]
    assert _by_code(after)[target["code"]]["path"] == steps
    assert len(course_calls) == built


async def test_path_endpoint_is_rate_limited_to_60_an_hour(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    code = rec["result"]["careers"][0]["code"]
    url = f"/api/recommendations/{rec['id']}/careers/{code}/path"
    statuses = [(await client.get(url)).status_code for _ in range(61)]
    assert statuses[:60] == [200] * 60 and statuses[60] == 429


async def test_concurrent_steers_both_get_recorded(
    client: AsyncClient, profile_id, course_calls, no_llm, engine
):
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.database import get_db
    from app.main import app
    from app.models.recommendation import Recommendation

    rec = await _create(client, profile_id)
    codes = [c["code"] for c in _strong(rec["result"])][:2]
    assert len(codes) == 2

    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def per_request_session():
        async with factory() as session:  # one session per request, as in production
            yield session

    app.dependency_overrides[get_db] = per_request_session
    try:
        responses = await asyncio.gather(*(_steer(client, rec["id"], c, "less") for c in codes))
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert [r.status_code for r in responses] == [200, 200]

    async with factory() as session:
        row = await session.scalar(
            select(Recommendation).where(Recommendation.id == uuid.UUID(rec["id"]))
        )
    assert sorted(a["code"] for a in row.steering) == sorted(codes)
    dismissed = {c["code"] for c in row.result["careers"] if c["dismissed"]}
    assert dismissed == set(codes)


async def test_steer_downgrades_model_used_when_no_llm_is_available(
    client: AsyncClient, profile_id, course_calls, counting_llm, monkeypatch
):
    rec = await _create(client, profile_id)
    assert rec["model_used"].startswith("onet-engine+")
    monkeypatch.setattr("app.budget.llm_or_none", lambda: None)
    code = rec["result"]["careers"][0]["code"]
    steered = (await _steer(client, rec["id"], code, "more")).json()
    assert steered["model_used"] == "onet-engine"


async def _legacy_rec(db, profile_id: str):
    from app.models.recommendation import Recommendation

    legacy = Recommendation(
        id=uuid.uuid4(),
        profile_id=uuid.UUID(profile_id),
        result={"version": 2, "release": "31.0", "careers": [], "constellations": []},
        model_used="onet-engine",
    )
    db.add(legacy)
    await db.commit()
    return legacy


async def test_steer_on_a_result_without_stored_normalisation_is_409(
    client: AsyncClient, profile_id, db, no_llm
):
    legacy = await _legacy_rec(db, profile_id)
    resp = await _steer(client, str(legacy.id), "15-2051.00", "less")
    assert resp.status_code == 409


async def test_path_on_a_result_without_stored_normalisation_is_409_not_500(
    client: AsyncClient, profile_id, db, no_llm
):
    legacy = await _legacy_rec(db, profile_id)
    resp = await client.get(f"/api/recommendations/{legacy.id}/careers/15-2051.00/path")
    assert resp.status_code == 409


async def test_a_stored_path_is_returned_without_taking_the_row_lock(
    client: AsyncClient, profile_id, course_calls, no_llm, engine
):
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.models.recommendation import Recommendation

    rec = await _create(client, profile_id)
    code = _strong(rec["result"])[0]["code"]
    url = f"/api/recommendations/{rec['id']}/careers/{code}/path"
    steps = (await client.get(url)).json()

    # Another transaction holds the row lock; a warm read must not wait for it.
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as holder:
        await holder.execute(
            select(Recommendation)
            .where(Recommendation.id == uuid.UUID(rec["id"]))
            .with_for_update()
        )
        resp = await asyncio.wait_for(client.get(url), timeout=5)
        await holder.rollback()
    assert resp.status_code == 200 and resp.json() == steps


def _one_course(topic) -> list[Course]:
    return [
        Course(
            title=f"{topic} basics",
            url="https://example.com/c",
            provider="youtube",
            channel="Example",
            description="d",
            relevance_score=0.9,
            rationale="r",
            duration_minutes=30,
        )
    ]


async def test_a_steer_during_a_path_build_is_not_lost(
    client: AsyncClient, profile_id, no_llm, engine, monkeypatch
):
    """The path is built with no row lock held, then only that career's path is written into
    the fresh row: a steer that lands while the courses are fetched survives."""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.database import get_db
    from app.main import app
    from app.models.recommendation import Recommendation

    rec = await _create(client, profile_id)
    target, other = (c["code"] for c in _strong(rec["result"])[:2])
    steer_statuses: list[int] = []

    async def fetch_that_steers(*, query_key, topic, phrase, db, teachers):
        if not steer_statuses:  # a user dismisses another card while the path builds
            resp = await asyncio.wait_for(_steer(client, rec["id"], other, "less"), timeout=5)
            steer_statuses.append(resp.status_code)
        return CourseFetch(_one_course(topic), False)

    monkeypatch.setattr(evidence, "fetch_many", each(fetch_that_steers))
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def per_request_session():
        async with factory() as session:  # one session per request, as in production
            yield session

    app.dependency_overrides[get_db] = per_request_session
    try:
        resp = await client.get(f"/api/recommendations/{rec['id']}/careers/{target}/path")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert resp.status_code == 200, resp.text
    assert steer_statuses == [200]

    async with factory() as session:
        row = await session.scalar(
            select(Recommendation).where(Recommendation.id == uuid.UUID(rec["id"]))
        )
    stored = _by_code(row.result)
    assert [a["code"] for a in row.steering] == [other]
    assert stored[other]["dismissed"] is True, "the steer must not be reverted by the path write"
    assert stored[target]["path"] == resp.json()


async def test_dismissing_the_career_while_its_path_builds_is_kept(
    client: AsyncClient, profile_id, no_llm, engine, monkeypatch
):
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.database import get_db
    from app.main import app
    from app.models.recommendation import Recommendation

    rec = await _create(client, profile_id)
    target = _strong(rec["result"])[0]["code"]
    steered: list[int] = []

    async def fetch_that_dismisses_the_target(*, query_key, topic, phrase, db, teachers):
        if not steered:
            resp = await asyncio.wait_for(_steer(client, rec["id"], target, "less"), timeout=5)
            steered.append(resp.status_code)
        return CourseFetch(_one_course(topic), False)

    monkeypatch.setattr(evidence, "fetch_many", each(fetch_that_dismisses_the_target))
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def per_request_session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = per_request_session
    try:
        resp = await client.get(f"/api/recommendations/{rec['id']}/careers/{target}/path")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert resp.status_code == 200 and resp.json(), resp.text
    assert steered == [200]
    async with factory() as session:
        row = await session.scalar(
            select(Recommendation).where(Recommendation.id == uuid.UUID(rec["id"]))
        )
    assert [a["code"] for a in row.steering] == [target]
    entry = _by_code(row.result).get(target)
    assert entry is None or entry["dismissed"] is True


async def test_a_path_built_from_a_ranking_fallback_is_returned_but_not_stored(
    client: AsyncClient, profile_id, no_llm, monkeypatch
):
    calls: list[str] = []

    async def fetch(*, query_key, topic, phrase, db, teachers):
        calls.append(query_key)
        return CourseFetch(_one_course(topic), len(calls) == 1)  # only the first falls back

    monkeypatch.setattr(evidence, "fetch_many", each(fetch))
    rec = await _create(client, profile_id)
    code = _strong(rec["result"])[0]["code"]
    url = f"/api/recommendations/{rec['id']}/careers/{code}/path"

    first = await client.get(url)
    assert first.status_code == 200 and first.json()
    stored = _by_code((await client.get(f"/api/recommendations/{rec['id']}")).json()["result"])
    assert stored[code]["path"] is None, "a path with a fallback step is not kept"

    built = len(calls)
    second = await client.get(url)
    assert len(calls) == 2 * built, "a later request builds the path again"
    stored = _by_code((await client.get(f"/api/recommendations/{rec['id']}")).json()["result"])
    assert stored[code]["path"] == second.json()


async def test_path_endpoint_404s_for_a_code_not_in_the_results(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    outside = next(c for c in ("11-1011.00", "99-9999.00") if c not in _by_code(rec["result"]))
    resp = await client.get(f"/api/recommendations/{rec['id']}/careers/{outside}/path")
    assert resp.status_code == 404
    resp = await client.get(f"/api/recommendations/{uuid.uuid4()}/careers/15-2051.00/path")
    assert resp.status_code == 404


async def _share(client: AsyncClient, rec_id: str) -> str:
    shared = await client.post(f"/api/recommendations/{rec_id}/share")
    assert shared.status_code == 200, shared.text
    share_id = shared.json()["share_id"]
    assert share_id and share_id != rec_id
    return share_id


async def test_share_and_public_carry_the_v2_result(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    share_id = await _share(client, rec["id"])
    public = await client.get(f"/api/recommendations/public/{share_id}")
    assert public.status_code == 200
    assert public.json()["result"] == {
        k: v for k, v in rec["result"].items() if k != "reserve_index"
    }


async def test_share_creates_one_share_id_and_keeps_it(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    first = await _share(client, rec["id"])
    assert await _share(client, rec["id"]) == first
    assert len(first) >= 20, "the share id is a random token, not guessable"
    other = await _create(client, profile_id, refresh=True)
    assert other["id"] != rec["id"]
    assert await _share(client, other["id"]) != first


async def test_the_public_lookup_never_takes_the_recommendation_id(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    await _share(client, rec["id"])
    assert (await client.get(f"/api/recommendations/public/{rec['id']}")).status_code == 404
    assert (await client.get(f"/api/recommendations/{rec['id']}/public")).status_code == 404
    assert (await client.get(f"/api/recommendations/public/{uuid.uuid4()}")).status_code == 404


async def test_an_unshared_recommendation_has_no_share_id(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    assert rec["share_id"] is None


async def test_the_public_payload_carries_no_owner_credential(
    client: AsyncClient, profile_id, course_calls, no_llm
):
    rec = await _create(client, profile_id)
    share_id = await _share(client, rec["id"])
    resp = await client.get(f"/api/recommendations/public/{share_id}")
    body = resp.json()
    assert set(body) == {"result", "model_used", "created_at"}
    assert rec["id"] not in resp.text and profile_id not in resp.text


# --- D: careers cut by a cap stay reachable ---


@pytest.fixture
def small_more(monkeypatch):
    """Cap the "more" cards at 2 a tier so the fixture's overflow also reaches the index."""
    monkeypatch.setattr(engine_config, "MORE_LIMIT", 2)
    monkeypatch.setattr(engine_config, "CAPS", {"strong": 3, "stretch": 1, "wildcard": 1})


def _reserve_cards(result: dict) -> list[dict]:
    return [c for c in result["careers"] if c["reserve"]]


async def test_reserve_cards_are_limited_and_the_rest_go_to_the_index(
    client: AsyncClient, profile_id, course_calls, counting_llm, small_more
):
    result = (await _create(client, profile_id))["result"]
    cards = _reserve_cards(result)
    index = result["reserve_index"]
    assert cards and index, "the fixture must overflow past the 'more' limit"
    for kind in ("stretch", "wildcard"):
        assert sum(c["reserve"] == kind for c in cards) <= engine_config.MORE_LIMIT
    assert any(c["reserve"] == "stretch" for c in cards)
    for c in cards:
        assert c["tier"] is None and c["dismissed"] is False
        assert (c["ring"], c["angle"]) == (0.0, 0.0)
        assert c["explanation_source"] == "template"
    assert all(
        set(e) == {"code", "title", "family", "reserve", "entry", "entry_reason"} for e in index
    )
    assert not {e["code"] for e in index} & {c["code"] for c in result["careers"]}
    # The LLM words only the shown careers; reserve cards and the index cost nothing.
    shown = [c for c in result["careers"] if c["tier"]]
    assert counting_llm.explanations == len(shown) > 0


async def test_every_career_that_passes_a_tier_is_shown_in_more_or_in_the_index(
    client: AsyncClient, profile_id, course_calls, no_llm, small_more, db
):
    from sqlalchemy import select

    from app.engine.normalise import NormalisedSkill
    from app.engine.pipeline import load_occupations
    from app.engine.score import (
        _is_stretch,
        _is_strong,
        _is_wildcard,
        profile_from_normalised,
        score_occupation,
    )
    from app.models.profile import Profile

    result = (await _create(client, profile_id))["result"]
    row = await db.scalar(select(Profile))
    profile = profile_from_normalised(
        {k: float(v) for k, v in row.riasec.items()},
        {k: float(v) for k, v in row.work_styles.items()},
        [NormalisedSkill(**n) for n in result["normalised_skills"]],
        education_level=row.education_level,
    )
    scored = [score_occupation(profile, o) for o in await load_occupations(db)]
    strong = sorted(
        (s for s in scored if _is_strong(s.components) and s.strong_allowed),
        key=lambda s: (-s.fit, s.code),
    )[: engine_config.CAPS["strong"]]
    strong_families = {s.family for s in strong}
    passing = {
        s.code
        for s in scored
        if (_is_strong(s.components) and s.strong_allowed)
        or _is_stretch(s.components)
        or (_is_wildcard(s.components) and s.family not in strong_families)
    }
    reachable = {c["code"] for c in result["careers"]} | {
        e["code"] for e in result["reserve_index"]
    }
    assert passing == reachable
    assert len(passing) > len([c for c in result["careers"] if c["tier"]])


async def test_card_endpoint_returns_a_stored_card_and_builds_an_index_card(
    client: AsyncClient, profile_id, course_calls, counting_llm, small_more
):
    rec = await _create(client, profile_id)
    result = rec["result"]
    url = f"/api/recommendations/{rec['id']}/careers"

    stored = _reserve_cards(result)[0]
    resp = await client.get(f"{url}/{stored['code']}")
    assert resp.status_code == 200 and resp.json() == stored

    entry = result["reserve_index"][0]
    explained = counting_llm.explanations
    resp = await client.get(f"{url}/{entry['code']}")
    assert resp.status_code == 200, resp.text
    card = resp.json()
    assert (card["code"], card["title"], card["family"]) == (
        entry["code"], entry["title"], entry["family"]
    )  # fmt: skip
    assert card["reserve"] == entry["reserve"] and card["tier"] is None
    assert card["explanation_source"] == "template" and card["explanation"]
    assert card["evidence"]["transferable"] is not None and card["dismissed"] is False
    assert counting_llm.explanations == explained
    # Built on demand, not stored.
    stored_after = (await client.get(f"/api/recommendations/{rec['id']}")).json()["result"]
    assert entry["code"] not in _by_code(stored_after)
    assert stored_after == result


async def test_card_endpoint_matches_the_ranking_after_steering(
    client: AsyncClient, profile_id, course_calls, no_llm, small_more
):
    rec = await _create(client, profile_id)
    steer_code = _strong(rec["result"])[0]["code"]
    steered = (await _steer(client, rec["id"], steer_code, "less")).json()["result"]
    code = steered["reserve_index"][0]["code"]
    card = (await client.get(f"/api/recommendations/{rec['id']}/careers/{code}")).json()
    # The index is ranked by fit, so a card built on demand must carry the replayed fit.
    cards = [c for c in steered["careers"] if c["reserve"] == card["reserve"]]
    assert cards and all(c["fit"] >= card["fit"] for c in cards)


async def test_card_endpoint_404s_for_a_code_that_did_not_pass_and_an_unknown_id(
    client: AsyncClient, profile_id, course_calls, no_llm, small_more
):
    rec = await _create(client, profile_id)
    known = {c["code"] for c in rec["result"]["careers"]} | {
        e["code"] for e in rec["result"]["reserve_index"]
    }
    outside = next(c for c in ("11-1011.00", "35-1011.00", "99-9999.00") if c not in known)
    assert (
        await client.get(f"/api/recommendations/{rec['id']}/careers/{outside}")
    ).status_code == 404
    assert (
        await client.get(f"/api/recommendations/{uuid.uuid4()}/careers/15-2051.00")
    ).status_code == 404


async def test_steer_accepts_a_reserve_card_and_an_index_only_career(
    client: AsyncClient, profile_id, course_calls, no_llm, small_more
):
    rec = await _create(client, profile_id)
    card = _reserve_cards(rec["result"])[0]
    assert (await _steer(client, rec["id"], card["code"], "less")).status_code == 200
    entry = rec["result"]["reserve_index"][0]
    assert (await _steer(client, rec["id"], entry["code"], "more")).status_code == 200


async def test_a_reserve_career_promoted_by_steering_gets_a_fresh_llm_explanation(
    client: AsyncClient, profile_id, course_calls, counting_llm, small_more
):
    rec = await _create(client, profile_id)
    reserve_codes = {c["code"] for c in _reserve_cards(rec["result"])}
    after = rec["result"]
    for c in _strong(rec["result"]):
        after = (await _steer(client, rec["id"], c["code"], "less")).json()["result"]
    promoted = [c for c in after["careers"] if c["tier"] and c["code"] in reserve_codes]
    assert promoted, "the test must see a reserve career move into a shown tier"
    assert all(c["explanation_source"] == "llm" for c in promoted)
    # And a career that stays in the reserve keeps its template without a call.
    still = [c for c in after["careers"] if c["reserve"]]
    assert all(c["explanation_source"] == "template" for c in still)


# --- D fix round: paths for index-only careers, dismissed rows, public payload ---


async def test_path_for_an_index_only_career_is_built_but_not_stored(
    client: AsyncClient, profile_id, course_calls, no_llm, small_more
):
    rec = await _create(client, profile_id)
    entry = rec["result"]["reserve_index"][0]
    url = f"/api/recommendations/{rec['id']}/careers/{entry['code']}/path"
    resp = await client.get(url)
    assert resp.status_code == 200, resp.text
    card = (await client.get(f"/api/recommendations/{rec['id']}/careers/{entry['code']}")).json()
    assert [s["gap"]["element_id"] for s in resp.json()] == [
        g["element_id"] for g in card["evidence"]["gaps"][:5]
    ]
    assert course_calls, "the path is built from the card's gaps"
    # Not persisted: the stored results keep their shape.
    stored = (await client.get(f"/api/recommendations/{rec['id']}")).json()["result"]
    assert stored == rec["result"]
    assert entry["code"] not in _by_code(stored)
    # Asked again, it is rebuilt.
    built = len(course_calls)
    assert (await client.get(url)).status_code == 200 and len(course_calls) > built


async def test_path_for_a_career_that_did_not_pass_is_still_404(
    client: AsyncClient, profile_id, course_calls, no_llm, small_more
):
    rec = await _create(client, profile_id)
    known = {c["code"] for c in rec["result"]["careers"]} | {
        e["code"] for e in rec["result"]["reserve_index"]
    }
    outside = next(c for c in ("11-1011.00", "35-1011.00", "99-9999.00") if c not in known)
    resp = await client.get(f"/api/recommendations/{rec['id']}/careers/{outside}/path")
    assert resp.status_code == 404


async def test_a_dismissed_career_never_calls_the_llm_and_keeps_its_text(
    client: AsyncClient, profile_id, course_calls, counting_llm, small_more
):
    rec = await _create(client, profile_id)
    cards = _reserve_cards(rec["result"])
    card, entry = cards[0], rec["result"]["reserve_index"][0]
    explained = counting_llm.explanations
    after = (await _steer(client, rec["id"], card["code"], "less")).json()["result"]
    got = _by_code(after)[card["code"]]
    assert got["dismissed"] is True and got["explanation"] == card["explanation"]
    assert card["title"] not in counting_llm.titles[explained:]
    # Index-only career dismissed: template, no model call for it.
    after = (await _steer(client, rec["id"], entry["code"], "less")).json()["result"]
    got = _by_code(after)[entry["code"]]
    assert got["dismissed"] is True and got["explanation_source"] == "template"
    new_llm = [
        c for c in after["careers"] if c["explanation_source"] == "llm" and c["tier"] is None
    ]
    assert new_llm == []
    # Shown careers may still be explained; the dismissed ones never reach the model.
    sent = counting_llm.titles[explained:]
    assert card["title"] not in sent and entry["title"] not in sent


async def test_the_public_payload_has_reserve_cards_but_no_index(
    client: AsyncClient, profile_id, course_calls, no_llm, small_more
):
    rec = await _create(client, profile_id)
    assert rec["result"]["reserve_index"]
    share_id = await _share(client, rec["id"])
    public = (await client.get(f"/api/recommendations/public/{share_id}")).json()["result"]
    assert "reserve_index" not in public
    assert _reserve_cards(public) == _reserve_cards(rec["result"])


# --- skills-led careers keep `entry` everywhere they are stored, replayed or returned ---


@pytest.fixture
def skills_led(monkeypatch, small_more):
    """No Strong or interest-led Stretch, and every career with any skills fit passes the door:
    one is shown, the rest fill the reserve cards and then the index."""
    monkeypatch.setattr(
        engine_config, "SKILLS_LED", {"percentile": 0.0, "interest_min": 0.0, "reserved": 1}
    )
    monkeypatch.setitem(engine_config.STRETCH, "interest_min", 1.01)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 1.01)


async def test_entry_is_returned_stored_replayed_and_shared(
    client: AsyncClient, profile_id, course_calls, no_llm, skills_led
):
    rec = await _create(client, profile_id)
    result = rec["result"]
    shown = [c for c in result["careers"] if c["tier"] == "stretch"]
    assert [c["entry"] for c in shown] == ["skills"]
    assert [c["entry"] for c in _reserve_cards(result) if c["reserve"] == "stretch"] == [
        "skills"
    ] * 2
    indexed = next(e for e in result["reserve_index"] if e["entry"] == "skills")

    card_url = f"/api/recommendations/{rec['id']}/careers/{indexed['code']}"
    assert (await client.get(card_url)).json()["entry"] == "skills"

    code = shown[0]["code"]
    assert (await client.get(f"/api/recommendations/{rec['id']}/careers/{code}/path")).is_success
    stored = (await client.get(f"/api/recommendations/{rec['id']}/careers/{code}")).json()
    assert stored["entry"] == "skills" and stored["path"]

    steered = (await _steer(client, rec["id"], code, "less")).json()["result"]
    assert _by_code(steered)[code]["entry"] == "skills"  # dismissed, still skills-led
    assert [c["entry"] for c in steered["careers"] if c["tier"] == "stretch"] == ["skills"]
    restored = (await _steer(client, rec["id"], code, "restore")).json()["result"]
    assert _by_code(restored)[code]["entry"] == "skills"

    share_id = await _share(client, rec["id"])
    public = (await client.get(f"/api/recommendations/public/{share_id}")).json()["result"]
    assert _by_code(public)[code]["entry"] == "skills"


def test_results_stored_before_entry_default_to_interest():
    entry = ReserveEntry(code="15-2051.00", title="t", family="f", reserve="stretch")
    assert entry.entry == "interest"
    assert CareerResult.model_fields["entry"].default == "interest"


# --- v2.3.4: a career picked while interests were neutral says nothing about interests ---


class RecordingLlm(CountingLlm):
    def __init__(self) -> None:
        super().__init__()
        self.prompts: list[str] = []

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        self.prompts.append(messages[-1]["content"])
        return await super().complete(
            messages, max_tokens=max_tokens, temperature=temperature, json_mode=json_mode
        )


@pytest.fixture
async def flat_profile_id(client: AsyncClient, db_with_fixture, monkeypatch, skills_led) -> str:
    """Every interest at 4 (neutral), so every career's interest fit is 0.5; a floor above that
    makes the flat-interest reason apply to each skills-led career."""
    monkeypatch.setitem(engine_config.SKILLS_LED, "interest_min", 0.6)
    resp = await client.post(
        "/api/profiles", json={**PROFILE, "riasec_direct": dict.fromkeys("RIASEC", 4)}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def test_flat_interest_careers_carry_no_interests_in_their_evidence_or_template(
    client: AsyncClient, flat_profile_id, course_calls, no_llm, skills_led
):
    rec = await _create(client, flat_profile_id)
    result = rec["result"]
    flat = [c for c in result["careers"] if c.get("entry_reason") == "flat_interests"]
    assert len(flat) >= 2, "shown and reserve cards both take part"
    assert all(c["evidence"]["interest_codes"] == [] for c in flat)
    assert not any("interest" in c["explanation"].lower() for c in flat)

    indexed = next(e for e in result["reserve_index"] if e["entry_reason"] == "flat_interests")
    card = (await client.get(f"/api/recommendations/{rec['id']}/careers/{indexed['code']}")).json()
    assert card["evidence"]["interest_codes"] == []
    assert "interest" not in card["explanation"].lower()


async def test_the_model_is_told_no_interests_for_a_flat_interest_career(
    client: AsyncClient, flat_profile_id, course_calls, monkeypatch, skills_led
):
    llm = RecordingLlm()
    monkeypatch.setattr("app.budget.llm_or_none", lambda: llm)
    result = (await _create(client, flat_profile_id))["result"]
    assert any(c.get("entry_reason") == "flat_interests" for c in result["careers"] if c["tier"])
    sent = {
        code: career
        for p in llm.prompts
        if p.startswith("Careers:")
        for code, career in sent_careers(p).items()
    }
    flat = [c["code"] for c in result["careers"] if c.get("entry_reason") == "flat_interests"]
    explained = [sent[code] for code in flat if code in sent]
    assert explained and all(c["interests"] == [] for c in explained)
