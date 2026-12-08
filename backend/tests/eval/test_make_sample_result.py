"""The landing page's sample result: only what the star chart needs (Phase 3, Task 9)."""

import sys
from pathlib import Path

from app.schemas.engine import CareerResult, ComponentsRead, Evidence, ResultsV2

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND / "scripts"))

from make_sample_result import (  # noqa: E402
    CAREER_KEYS,
    DEFAULT_PERSONA,
    LABEL,
    sample_payload,
)


def _career(code: str, tier: str | None, **kw) -> CareerResult:
    base = dict(
        code=code,
        title=f"Career {code}",
        family="Computing and maths",
        tier=tier,
        fit=0.8,
        components=ComponentsRead(interest=0.7, skills=0.6, work_style=0.5),
        confidence=0.9,
        ring=0.2,
        angle=12.345678,
        evidence=Evidence(
            transferable=[],
            interest_codes=["I"],
            styles_aligned=[],
            gaps=[],
            job_zone=4,
            job_zone_label="Considerable preparation",
            unmatched_skills=[],
        ),
        explanation="A template explanation.",
        explanation_source="template",
        dismissed=False,
    )
    base.update(kw)
    return CareerResult(**base)


def _results() -> ResultsV2:
    return ResultsV2(
        release="30.0",
        careers=[
            _career("15-2051.00", "strong"),
            _career("15-1252.00", "stretch", fit=0.61),
            _career("27-1024.00", None, reserve="stretch"),
            _career("29-1141.00", None),  # untiered, not a reserve: not in the sample
        ],
        constellations=[("15-2051.00", "15-1252.00")],
        unmatched_skills=["Basket weaving"],
        normalised_skills=[],
        profile_hints=["few_skills"],
    )


def test_payload_keeps_only_chart_fields() -> None:
    out = sample_payload(_results(), "A sample profile")
    assert set(out) == {"version", "label", "careers", "constellations"}
    assert out["version"] == 2
    for c in out["careers"]:
        assert set(c) == set(CAREER_KEYS)
        assert "explanation" not in c and "evidence" not in c and "components" not in c


def test_payload_keeps_tiered_and_reserve_careers_only() -> None:
    out = sample_payload(_results(), "A sample profile")
    codes = [c["code"] for c in out["careers"]]
    assert codes == ["15-2051.00", "15-1252.00", "27-1024.00"]
    assert out["careers"][2]["reserve"] == "stretch"
    assert out["careers"][2]["tier"] is None


def test_payload_rounds_placement_and_keeps_constellations() -> None:
    out = sample_payload(_results(), "A sample profile")
    assert out["careers"][0]["angle"] == 12.346
    assert out["constellations"] == [["15-2051.00", "15-1252.00"]]


def test_label_is_the_plain_one_liner() -> None:
    out = sample_payload(_results(), "A data student who likes design")
    assert out["label"] == "Sample profile: A data student who likes design"


def test_default_persona_has_a_label() -> None:
    assert DEFAULT_PERSONA in LABEL
    assert LABEL[DEFAULT_PERSONA]
