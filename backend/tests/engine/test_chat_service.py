"""One Vantage turn over a real v2 recommendation: the model sees the evidence, not legacy data."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine import config as engine_config
from app.services.chat import service
from tests.engine.test_recommendations_api import PROFILE


@pytest.fixture(autouse=True)
def _strong_tier_exists(monkeypatch):
    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.0)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.9)
    monkeypatch.setattr("app.routers.recommendations.llm_or_none", lambda: None)


async def test_send_message_puts_profile_evidence_and_steering_in_the_prompt(
    client: AsyncClient, db: AsyncSession, db_with_fixture, monkeypatch
):
    seen: list[dict] = []

    async def fake_chat_completion(*, model, messages, temperature, max_tokens):
        seen.extend(messages)
        return {"choices": [{"message": {"content": "  Because of your Python.  "}}]}

    monkeypatch.setattr(service.groq, "chat_completion", fake_chat_completion)
    profile = (await client.post("/api/profiles", json=PROFILE)).json()
    rec = (await client.post("/api/recommendations", json={"profile_id": profile["id"]})).json()
    top = next(c for c in rec["result"]["careers"] if c["tier"] == "strong")
    steered = await client.post(
        f"/api/recommendations/{rec['id']}/steer", json={"code": top["code"], "action": "less"}
    )
    assert steered.status_code == 200

    reply = await service.send_message(
        recommendation_id=uuid.UUID(rec["id"]), user_text="Why?", attachment=None, db=db
    )

    assert reply.content == "Because of your Python."
    system = seen[0]["content"]
    assert (
        "Only state facts present in the evidence; say when something is not in the data." in system
    )
    assert "Investigative" in system and "Innovation" in system  # RIASEC and work-style names
    assert top["title"] in system and "Dismissed by the user" in system
    assert "Steering history" in system
    assert "roadmap" not in system.lower() and "Big Five" not in system


async def _rec_and_career(client, db_with_fixture):
    from app.engine.routes import build_routes

    profile = (await client.post("/api/profiles", json=PROFILE)).json()
    rec = (await client.post("/api/recommendations", json={"profile_id": profile["id"]})).json()
    for c in rec["result"]["careers"]:
        r = await build_routes(c["code"], db_with_fixture)
        if not r.empty and r.training.experience and " in related work" in r.training.experience:
            return rec, c, r
    raise AssertionError("no shown career with education and experience data")


async def test_a_scoped_career_puts_its_routes_headline_and_evidence_in_the_prompt(
    client: AsyncClient, db: AsyncSession, db_with_fixture, monkeypatch
):
    seen: list[dict] = []

    async def fake(*, model, messages, temperature, max_tokens):
        seen.extend(messages)
        return {"choices": [{"message": {"content": "Okay."}}]}

    monkeypatch.setattr(service.groq, "chat_completion", fake)
    rec, career, routes = await _rec_and_career(client, db_with_fixture)

    await service.send_message(
        recommendation_id=uuid.UUID(rec["id"]),
        user_text="How do I get in?",
        attachment=None,
        db=db,
        career_code=career["code"],
    )
    system = seen[0]["content"]
    assert f"Routes in for {career['title']}" in system
    assert routes.levels[0].bucket in system
    assert routes.training.experience in system


async def test_no_routes_without_a_career_code_or_for_a_career_outside_the_recommendation(
    client: AsyncClient, db: AsyncSession, db_with_fixture, monkeypatch
):
    seen: list[dict] = []

    async def fake(*, model, messages, temperature, max_tokens):
        seen.clear()
        seen.extend(messages)
        return {"choices": [{"message": {"content": "Okay."}}]}

    monkeypatch.setattr(service.groq, "chat_completion", fake)
    rec, _career, _routes = await _rec_and_career(client, db_with_fixture)
    for code in (None, "00-0000.00"):
        await service.send_message(
            recommendation_id=uuid.UUID(rec["id"]),
            user_text="Hi",
            attachment=None,
            db=db,
            career_code=code,
        )
        assert "Routes in for" not in seen[0]["content"]


async def test_the_time_guard_still_rejects_a_duration_that_is_not_in_the_routes_context(
    client: AsyncClient, db: AsyncSession, db_with_fixture, monkeypatch
):
    rec, career, routes = await _rec_and_career(client, db_with_fixture)
    years = routes.training.experience.split("usually ")[1].split(" in related")[0]
    assert "17 years" not in routes.training.experience
    replies = iter(
        [
            f"People usually need {years} of experience.",  # in the context: allowed
            "It takes 17 years to get in.",  # invented
            "Still 17 years.",  # the retry repeats it
        ]
    )

    async def fake(*, model, messages, temperature, max_tokens):
        return {"choices": [{"message": {"content": next(replies)}}]}

    monkeypatch.setattr(service.groq, "chat_completion", fake)
    kwargs = {
        "recommendation_id": uuid.UUID(rec["id"]),
        "attachment": None,
        "db": db,
        "career_code": career["code"],
    }
    ok = await service.send_message(user_text="Experience?", **kwargs)
    assert years in ok.content
    bad = await service.send_message(user_text="How long?", **kwargs)
    assert "17" not in bad.content
    assert "The data does not give a time estimate for this." in bad.content


async def test_the_chat_endpoint_passes_career_code_through(
    client: AsyncClient, db_with_fixture, monkeypatch
):
    seen: list[dict] = []

    async def fake(*, model, messages, temperature, max_tokens):
        seen.extend(messages)
        return {"choices": [{"message": {"content": "Okay."}}]}

    monkeypatch.setattr(service.groq, "chat_completion", fake)
    rec, career, _routes = await _rec_and_career(client, db_with_fixture)
    resp = await client.post(
        f"/api/chat/{rec['id']}/messages",
        data={"message": "How do I get in?", "career_code": career["code"]},
    )
    assert resp.status_code == 200
    assert f"Routes in for {career['title']}" in seen[0]["content"]
