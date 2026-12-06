"""
Tests for the Stage 2.5 LLM career proposal helper (`run_proposal`).

All tests mock the Groq client; no real API calls are made. The legacy /api/recommendations
integration tests were removed with the v2 pipeline; Task 9 deletes the proposer itself.
"""

import json
import uuid
from unittest.mock import AsyncMock

import pytest

from app.models.career import Career

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

_PROPOSAL_RESPONSE = {
    "proposed_careers": [
        {
            "name": "Synthetic Data Engineer",
            "description": (
                "Design and generate high-quality synthetic datasets for ML pipelines. "
                "Works at the intersection of data engineering and privacy compliance."
            ),
            "category": "Computer & Mathematical",
            "required_skills": [
                "Python",
                "Data Generation",
                "Privacy Engineering",
                "SQL",
                "ML Pipelines",
            ],
            "optional_skills": ["Differential Privacy", "GANs"],
            "personality_fit": {
                "openness": 72,
                "conscientiousness": 78,
                "extraversion": 38,
                "agreeableness": 58,
                "neuroticism": 32,
            },
            "difficulty": "medium",
            "growth_potential": "high",
            "rationale": (
                "The user's Python and SQL skills directly map to this role, and their "
                "interest in data aligns with the synthetic data generation focus."
            ),
        }
    ]
}


def _mock_groq_response(payload: dict):
    """Return an AsyncMock that simulates a Groq chat_completion response."""
    mock = AsyncMock(
        return_value={
            "choices": [{"message": {"content": json.dumps(payload)}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 200},
        }
    )
    return mock


def _career_fixture(suffix: str, *, source: str = "manual", verified: bool = True) -> Career:
    return Career(
        id=uuid.uuid4(),
        name=f"Test Career {suffix}",
        slug=f"test-career-{suffix}",
        description="A career used in tests.",
        required_skills=["COBOL"],  # no overlap with VALID_PROFILE skills
        optional_skills=[],
        personality_fit={
            "openness": 50,
            "conscientiousness": 50,
            "extraversion": 50,
            "agreeableness": 50,
            "neuroticism": 50,
        },
        difficulty="medium",
        growth_potential="medium",
        category="Other",
        source=source,
        verified=verified,
    )


# ---------------------------------------------------------------------------
# Unit-level tests for services/proposer.py
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_proposal_returns_career_dicts(monkeypatch):
    """proposer.run_proposal returns validated dicts when the LLM responds correctly."""
    import app.services.proposer as proposer_mod

    monkeypatch.setattr(
        proposer_mod.groq, "chat_completion", _mock_groq_response(_PROPOSAL_RESPONSE)
    )

    from app.services.proposer import run_proposal

    result = await run_proposal(
        profile={
            "skills": ["Python"],
            "interests": ["data"],
            "personality": {
                "openness": 70,
                "conscientiousness": 80,
                "extraversion": 40,
                "agreeableness": 60,
                "neuroticism": 30,
            },
        },
        top_career_names=["Data Scientist"],
        existing_names={"Data Scientist"},
        model="openai/gpt-oss-120b",
    )

    assert len(result) == 1
    assert result[0]["name"] == "Synthetic Data Engineer"
    assert result[0]["source"] == "llm_proposed"
    assert result[0]["verified"] is False
    assert result[0]["slug"].startswith("proposed-")
    assert "rationale" in result[0]


@pytest.mark.asyncio
async def test_run_proposal_deduplicates_existing_names(monkeypatch):
    """A proposed career whose name matches an existing career is silently dropped."""
    import app.services.proposer as proposer_mod

    # Existing names contains the proposed career name
    existing = {"Synthetic Data Engineer", "Data Scientist"}
    monkeypatch.setattr(
        proposer_mod.groq, "chat_completion", _mock_groq_response(_PROPOSAL_RESPONSE)
    )

    from app.services.proposer import run_proposal

    result = await run_proposal(
        profile={
            "skills": [],
            "interests": [],
            "personality": {
                "openness": 50,
                "conscientiousness": 50,
                "extraversion": 50,
                "agreeableness": 50,
                "neuroticism": 50,
            },
        },
        top_career_names=[],
        existing_names=existing,
        model="openai/gpt-oss-120b",
    )
    assert result == []


@pytest.mark.asyncio
async def test_run_proposal_returns_empty_on_validation_failure(monkeypatch):
    """On two consecutive validation failures, run_proposal returns [] without raising."""
    import app.services.proposer as proposer_mod

    bad_mock = AsyncMock(
        return_value={
            "choices": [{"message": {"content": '{"not_the_right_key": []}'}}],
            "usage": {},
        }
    )
    monkeypatch.setattr(proposer_mod.groq, "chat_completion", bad_mock)

    from app.services.proposer import run_proposal

    result = await run_proposal(
        profile={
            "skills": [],
            "interests": [],
            "personality": {
                "openness": 50,
                "conscientiousness": 50,
                "extraversion": 50,
                "agreeableness": 50,
                "neuroticism": 50,
            },
        },
        top_career_names=[],
        existing_names=set(),
        model="openai/gpt-oss-120b",
    )
    assert result == []
