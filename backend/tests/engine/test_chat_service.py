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
