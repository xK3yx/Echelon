import pytest
from pydantic import ValidationError

from app.engine.interests import riasec_from_answers, riasec_from_direct
from app.schemas.engine import ProfileV2

BASE = {
    "skills": ["Python"],
    "education_level": "bachelors",
    "riasec_direct": {"R": 1, "I": 2, "A": 3, "S": 4, "E": 5, "C": 6},
    "work_styles": {"1.D.1.a": 3},
}


def test_all_like_gives_seven():
    items = [{"id": f"q{i}", "area": "I"} for i in range(5)]
    assert riasec_from_answers({f"q{i}": 2 for i in range(5)}, items)["I"] == 7.0


def test_all_dislike_gives_one():
    items = [{"id": "q1", "area": "R"}]
    assert riasec_from_answers({"q1": 0}, items)["R"] == 1.0


def test_mixed_answers_average_per_area():
    items = [{"id": "a", "area": "S"}, {"id": "b", "area": "S"}, {"id": "c", "area": "E"}]
    out = riasec_from_answers({"a": 2, "b": 0, "c": 1}, items)
    assert out["S"] == 4.0 and out["E"] == 4.0
    assert set(out) == {"R", "I", "A", "S", "E", "C"}


def test_area_without_items_is_neutral():
    out = riasec_from_answers({"a": 2}, [{"id": "a", "area": "S"}])
    assert out["R"] == 4.0 and out["S"] == 7.0


def test_direct_is_identity_as_floats():
    out = riasec_from_direct({"R": 1, "I": 7})
    assert out == {"R": 1.0, "I": 7.0}
    assert all(isinstance(v, float) for v in out.values())


def test_profile_skills_are_trimmed_and_deduplicated_case_insensitively():
    p = ProfileV2(**{**BASE, "skills": [" Python ", "python", "SQL", "PYTHON"]})
    assert p.skills == ["Python", "SQL"]


@pytest.mark.parametrize(
    "skills", [["x" * 81], [" "], [f"s{i}" for i in range(61)]], ids=["long", "blank", "many"]
)
def test_profile_skill_limits(skills):
    with pytest.raises(ValidationError):
        ProfileV2(**{**BASE, "skills": skills})


def test_profile_needs_exactly_one_interest_source():
    with pytest.raises(ValidationError):
        ProfileV2(**{**BASE, "riasec_direct": None})
    with pytest.raises(ValidationError):
        ProfileV2(**{**BASE, "interest_answers": {"q1": 1}})


def test_profile_value_ranges():
    for bad in ({"interest_answers": {"q1": 3}, "riasec_direct": None},):
        with pytest.raises(ValidationError):
            ProfileV2(**{**BASE, **bad})
    with pytest.raises(ValidationError):
        ProfileV2(**{**BASE, "riasec_direct": {**BASE["riasec_direct"], "R": 0}})
    with pytest.raises(ValidationError):
        ProfileV2(**{**BASE, "work_styles": {"1.D.1.a": 6}})
