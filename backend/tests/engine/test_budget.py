"""The daily AI budget: strangers cannot drain the free Groq, YouTube and Tavily quotas."""

import asyncio
import datetime as dt

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import budget
from app.config import settings
from app.limiter import limiter
from app.services.courses import aggregator, tavily, youtube
from tests.conftest import PROFILE

MESSAGE = "Echelon's free AI allowance for today is used up. Try again tomorrow."


@pytest.fixture(autouse=True)
async def _clean_budget(engine):
    async def wipe():
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM ai_budget"))

    limiter.reset()
    await wipe()
    yield
    await wipe()


@pytest.fixture
def spent(monkeypatch):
    monkeypatch.setattr(settings, "daily_ai_request_cap", 0)


class NeverCalled:
    async def complete(self, *args, **kwargs):
        raise AssertionError("the model must not be called over the cap")


async def test_try_spend_stops_at_the_cap(db, monkeypatch):
    monkeypatch.setattr(settings, "daily_ai_request_cap", 3)
    assert [await budget.try_spend(db) for _ in range(4)] == [True, True, True, False]
    assert await budget.try_spend(db, n=5) is False


async def test_try_spend_is_atomic_across_sessions(engine, monkeypatch):
    monkeypatch.setattr(settings, "daily_ai_request_cap", 5)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def spend() -> bool:
        async with factory() as session:
            return await budget.try_spend(session)

    assert sum(await asyncio.gather(*[spend() for _ in range(12)])) == 5


async def test_the_count_resets_on_a_new_utc_day(db, monkeypatch):
    monkeypatch.setattr(settings, "daily_ai_request_cap", 1)
    monkeypatch.setattr(budget, "_today", lambda: dt.date(2026, 12, 9))
    assert await budget.try_spend(db) is True
    assert await budget.try_spend(db) is False
    monkeypatch.setattr(budget, "_today", lambda: dt.date(2026, 12, 10))
    assert await budget.try_spend(db) is True


async def _recommend(client: AsyncClient) -> dict:
    profile = (await client.post("/api/profiles", json=PROFILE)).json()
    resp = await client.post("/api/recommendations", json={"profile_id": profile["id"]})
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_over_the_cap_a_recommendation_uses_templates(
    client: AsyncClient, db_with_fixture, spent, monkeypatch
):
    monkeypatch.setattr("app.budget.llm_or_none", lambda: NeverCalled())
    rec = await _recommend(client)
    careers = rec["result"]["careers"]
    assert careers and all(c["explanation_source"] == "template" for c in careers)
    assert rec["model_used"] == "onet-engine"
    steered = await client.post(
        f"/api/recommendations/{rec['id']}/steer",
        json={"code": careers[0]["code"], "action": "less"},
    )
    assert steered.status_code == 200


async def test_over_the_cap_chat_returns_503_with_the_message(
    client: AsyncClient, db_with_fixture, spent
):
    rec = await _recommend(client)
    resp = await client.post(f"/api/chat/{rec['id']}/messages", data={"message": "Why?"})
    assert resp.status_code == 503
    assert resp.json()["error"]["message"] == MESSAGE
    assert (await client.get(f"/api/chat/{rec['id']}/messages")).json()["messages"] == []


async def test_over_the_cap_course_search_calls_no_provider(db, spent, monkeypatch):
    async def never(*args, **kwargs):
        raise AssertionError("no provider call over the cap")

    monkeypatch.setattr(youtube, "search_courses", never)
    monkeypatch.setattr(tavily, "search_courses", never)
    fetched = await aggregator.fetch_courses(
        query_key="over-the-cap", career_name="X", gap_skills=["a"], db=db
    )
    assert fetched.courses == [] and fetched.fell_back is True


async def test_over_the_cap_resume_parsing_returns_503(client: AsyncClient, spent, monkeypatch):
    async def never(*args, **kwargs):
        raise AssertionError("no model call over the cap")

    monkeypatch.setattr("app.routers.resume.extract_via_llm", never)
    cv = (
        "Jane Doe\njane@example.com\n\nExperience\nData analyst, 2022 - 2025\n\n"
        "Education\nBachelor of Science, 2021\n\nSkills\nPython, SQL, Excel\n"
    )
    resp = await client.post("/api/resume/parse", files={"file": ("cv.txt", cv, "text/plain")})
    assert resp.status_code == 503, resp.text
    assert resp.json()["error"]["message"] == MESSAGE
