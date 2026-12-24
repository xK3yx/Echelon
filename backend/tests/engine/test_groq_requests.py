"""How many Groq requests a result costs, and what a rate limit does to it. The network call is
faked; everything above it (client, fallback, pipeline) is real."""

import logging

import pytest

from app.config import settings
from app.engine import config as engine_config
from app.engine.llm import GroqLlm
from app.llm import client as groq
from tests.conftest import PROFILE
from tests.explaining import answer_all, is_explanation

SMALL, LARGE = "openai/gpt-oss-20b", "openai/gpt-oss-120b"
MINUTE_LIMIT = "Rate limit reached on tokens per minute (TPM): Limit 8000"
DAY_LIMIT = "Rate limit reached on requests per day (RPD): Limit 1000"


class FakeResponse:
    def __init__(self, status_code: int, body) -> None:
        self.status_code = status_code
        self.text = str(body)
        self._body = body

    def json(self):
        return self._body


class FakeGroq:
    """Answers every request; a model in `limited` gets a 429 with that message."""

    def __init__(self, limited: dict[str, str] | None = None) -> None:
        self.limited = limited or {}
        self.models: list[str] = []

    async def post(self, payload: dict) -> FakeResponse:
        model, messages = payload["model"], payload["messages"]
        self.models.append(model)
        if model in self.limited:
            return FakeResponse(429, {"error": {"message": self.limited[model]}})
        if is_explanation(messages):
            content = answer_all(messages, "A reasonable match for your background.")
        else:
            content = '{"skills": {}}'
        return FakeResponse(
            200,
            {
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 2100, "completion_tokens": 900},
            },
        )


@pytest.fixture
def fake_groq(monkeypatch):
    fake = FakeGroq()
    monkeypatch.setattr(groq, "_post", fake.post)
    monkeypatch.setattr(settings, "groq_api_key", "test-key")
    monkeypatch.setattr("app.budget.llm_or_none", GroqLlm)
    groq.reset_daily_limits()
    yield fake
    groq.reset_daily_limits()


@pytest.fixture(autouse=True)
def _strong_tier_exists(monkeypatch):
    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.0)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.9)


async def _result(client, **profile) -> dict:
    created = await client.post("/api/profiles", json={**PROFILE, **profile})
    assert created.status_code == 201, created.text
    resp = await client.post("/api/recommendations", json={"profile_id": created.json()["id"]})
    assert resp.status_code == 201, resp.text
    return resp.json()["result"]


def _sources(result) -> set[str]:
    return {c["explanation_source"] for c in result["careers"] if c["tier"]}


async def test_a_new_result_with_matched_skills_costs_at_most_two_requests(
    client, db_with_fixture, fake_groq, caplog
):
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    result = await _result(client, skills=["Python", "statistics", "writing"])
    assert _sources(result) == {"llm"}
    assert 1 <= len(fake_groq.models) <= 2
    assert "prompt_tokens=2100 | completion_tokens=900" in caplog.text


@pytest.mark.parametrize("limited, other", [(SMALL, LARGE), (LARGE, SMALL)])
async def test_a_429_on_one_model_is_answered_by_the_other(fake_groq, limited, other):
    fake_groq.limited = {limited: MINUTE_LIMIT}
    await groq.chat_completion(model=limited, messages=[], temperature=0, max_tokens=10)
    assert fake_groq.models == [limited, other]


async def test_a_429_on_one_model_still_gives_ai_wording(client, db_with_fixture, fake_groq):
    fake_groq.limited = {SMALL: MINUTE_LIMIT}
    result = await _result(client, skills=["Python", "statistics"])
    assert _sources(result) == {"llm"}
    assert fake_groq.models == [SMALL, LARGE]


async def test_a_429_on_both_models_still_gives_a_full_result(client, db_with_fixture, fake_groq):
    fake_groq.limited = {SMALL: MINUTE_LIMIT, LARGE: MINUTE_LIMIT}
    result = await _result(client, skills=["Python", "statistics"])
    assert _sources(result) == {"template"}
    assert all(c["explanation"] for c in result["careers"])
    assert fake_groq.models == [SMALL, LARGE]


async def _ask(model: str = SMALL):
    await groq.chat_completion(model=model, messages=[], temperature=0, max_tokens=10)


async def test_a_daily_limit_skips_that_model_for_fifteen_minutes(fake_groq, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(groq, "_clock", lambda: now[0])
    fake_groq.limited = {SMALL: DAY_LIMIT}
    await _ask()
    now[0] += 14 * 60
    await _ask()
    assert fake_groq.models == [SMALL, LARGE, LARGE]
    now[0] += 2 * 60
    fake_groq.limited = {}
    await _ask()
    assert fake_groq.models[-1] == SMALL


async def test_a_minute_limit_is_tried_again_at_once(fake_groq):
    fake_groq.limited = {SMALL: MINUTE_LIMIT}
    await _ask()
    await _ask()
    assert fake_groq.models == [SMALL, LARGE, SMALL, LARGE]


async def test_with_both_at_their_daily_limit_the_error_is_the_usual_429(fake_groq):
    fake_groq.limited = {SMALL: DAY_LIMIT, LARGE: DAY_LIMIT}
    for _ in range(2):
        with pytest.raises(groq.GroqError) as error:
            await _ask()
        assert error.value.status_code == 429
    assert fake_groq.models == [SMALL, LARGE, SMALL]


async def test_the_image_model_has_no_fallback(fake_groq):
    fake_groq.limited = {settings.groq_model_chat_vision: MINUTE_LIMIT}
    with pytest.raises(groq.GroqError):
        await _ask(settings.groq_model_chat_vision)
    assert fake_groq.models == [settings.groq_model_chat_vision]


async def test_the_fallback_can_be_turned_off(fake_groq, monkeypatch):
    monkeypatch.setattr(settings, "groq_fallback_models", SMALL)
    fake_groq.limited = {SMALL: MINUTE_LIMIT}
    with pytest.raises(groq.GroqError):
        await _ask()
    assert fake_groq.models == [SMALL]


async def test_other_errors_do_not_fall_back(fake_groq, monkeypatch):
    async def broken(payload):
        fake_groq.models.append(payload["model"])
        return FakeResponse(500, "boom")

    monkeypatch.setattr(groq, "_post", broken)
    with pytest.raises(groq.GroqError):
        await _ask()
    assert fake_groq.models == [SMALL]


async def test_a_groq_error_carries_the_code_from_the_reply(monkeypatch):
    async def post(payload):
        return FakeResponse(400, {"error": {"code": "json_validate_failed", "message": "x"}})

    monkeypatch.setattr(groq, "_post", post)
    monkeypatch.setattr(settings, "groq_api_key", "test-key")
    with pytest.raises(groq.GroqError) as caught:
        await groq.chat_completion(model=SMALL, messages=[], temperature=0.0, max_tokens=10)
    assert (caught.value.status_code, caught.value.code) == (400, "json_validate_failed")
