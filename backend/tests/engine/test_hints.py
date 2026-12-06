from app.engine.hints import profile_hints
from app.schemas.engine import ResultsV2

SPREAD = {"R": 2.0, "I": 6.0, "A": 3.0, "S": 3.0, "E": 3.0, "C": 4.0}
FLAT = dict.fromkeys("RIASEC", 4.0)


def test_rich_profile_has_no_hints():
    assert profile_hints(SPREAD, 5) == []


def test_few_skills_and_flat_interests_come_in_a_fixed_order():
    assert profile_hints(FLAT, 1) == ["few_skills", "flat_interests"]
    assert profile_hints(FLAT, 0) == ["few_skills", "flat_interests"]


def test_each_hint_stands_alone():
    assert profile_hints(SPREAD, 2) == ["few_skills"]
    assert profile_hints(FLAT, 6) == ["flat_interests"]


def test_exactly_three_skills_is_not_few():
    assert profile_hints(SPREAD, 3) == []
    assert profile_hints(SPREAD, 2) == ["few_skills"]


def test_a_spread_of_exactly_two_is_not_flat():
    edge = {**FLAT, "R": 3.0, "I": 5.0}  # 5 - 3 = 2.0
    assert profile_hints(edge, 5) == []
    assert profile_hints({**FLAT, "R": 3.1, "I": 5.0}, 5) == ["flat_interests"]


def test_stored_results_without_hints_stay_valid():
    r = ResultsV2(
        release="31.0", careers=[], constellations=[], unmatched_skills=[], normalised_skills=[]
    )
    assert r.profile_hints == []
