"""run_pipeline end to end on the 30-occupation fixture (no network, no HTTP)."""

from types import SimpleNamespace

import pytest

from app.engine import config as engine_config
from app.engine.interests import riasec_from_direct
from app.engine.pipeline import run_pipeline
from tests.conftest import PROFILE
from tests.explaining import answer_all, is_explanation, sent_careers


@pytest.fixture(autouse=True)
def _strong_tier_exists(monkeypatch):
    """As in the API tests: lower the strong bar so the fixture has strong careers."""
    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.0)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.9)


def _row(**overrides):
    return (
        SimpleNamespace(
            skills=list(PROFILE["skills"]),
            riasec=riasec_from_direct(PROFILE["riasec_direct"]),
            work_styles=dict(PROFILE["work_styles"]),
            education_level=PROFILE["education_level"],
        ).__dict__
        | overrides
    )


class CountingLlm:
    def __init__(self) -> None:
        self.explained: list[str] = []

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        if not is_explanation(messages):
            return '{"skills": {}}'
        self.explained.extend(sent_careers(messages[-1]["content"]))
        return answer_all(messages, "A reasonable match for your background.")


async def test_a_diploma_profile_gets_no_zone_5_strong_career(db_with_fixture):
    masters = await run_pipeline(
        SimpleNamespace(**_row(education_level="masters")), db_with_fixture, None, []
    )
    strong_zones = [c.evidence.job_zone for c in masters.careers if c.tier == "strong"]
    assert 5 in strong_zones, "the test needs a zone-5 career that is strong for a masters"

    diploma = await run_pipeline(
        SimpleNamespace(**_row(education_level="diploma")), db_with_fixture, None, []
    )
    strong = [c for c in diploma.careers if c.tier == "strong"]
    assert strong and all(c.evidence.job_zone <= 4 for c in strong)


async def test_a_career_that_was_never_shown_gets_the_model_when_it_is_shown(db_with_fixture):
    """A dismissed reserve career that is restored and promoted had only a template card,
    so it is worded by the model, even though a dismissed row stores no reserve."""
    row = SimpleNamespace(**_row())
    base = await run_pipeline(row, db_with_fixture, None, [])
    target = next(c for c in base.careers if c.tier == "strong")
    # How a dismissed reserve row is stored: no tier, no reserve, template text.
    stored = base.model_copy(deep=True)
    for c in stored.careers:
        if c.code == target.code:
            c.tier, c.reserve, c.dismissed = None, None, True
            c.explanation, c.explanation_source = "Template text.", "template"

    llm = CountingLlm()
    again = await run_pipeline(row, db_with_fixture, llm, [], previous=stored)
    card = next(c for c in again.careers if c.code == target.code)
    assert card.tier == "strong" and card.explanation_source == "llm"
    others = [c for c in again.careers if c.tier and c.code != target.code]
    assert all(c.explanation_source == "template" for c in others), "shown cards are reused"


async def test_a_restored_shown_career_keeps_its_model_wording(db_with_fixture):
    row = SimpleNamespace(**_row())
    llm = CountingLlm()
    base = await run_pipeline(row, db_with_fixture, llm, [])
    target = next(c for c in base.careers if c.tier == "strong")
    assert target.explanation_source == "llm"
    stored = base.model_copy(deep=True)
    for c in stored.careers:
        if c.code == target.code:  # how a dismissed shown row is stored
            c.tier, c.reserve, c.dismissed = None, None, True

    calls = len(llm.explained)
    again = await run_pipeline(row, db_with_fixture, llm, [], previous=stored)
    card = next(c for c in again.careers if c.code == target.code)
    assert card.explanation == target.explanation and card.explanation_source == "llm"
    assert len(llm.explained) == calls
