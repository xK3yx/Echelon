import dataclasses

import pytest

from app.engine import config
from app.engine.families import FAMILIES
from app.engine.score import (
    Scored,
    assign_tiers,
    constellations,
    interest_component,
    place,
    run_engine,
    score_occupation,
)
from tests.engine.conftest import (
    DATA_PROFILE,
    FLAT_NO_SKILLS_PROFILE,
    NO_SKILLS_PROFILE,
    OCC,
    OCC_LIST,
)

OCC_DS = OCC["15-2051.00"]


def _scored(code, family, fit, interest, skills=0.5, ws=0.5, tier=None, dismissed=False):
    from app.engine.score import Components

    return Scored(
        code=code,
        family=family,
        fit=fit,
        components=Components(interest, skills, ws),
        tier=tier,
        confidence=1.0,
        dismissed=dismissed,
    )


def test_interest_flat_vector_is_neutral():
    assert interest_component({k: 4 for k in "RIASEC"}, OCC_DS.interests) == 0.5


def test_data_scientist_scores_higher_for_data_profile():
    ds = score_occupation(DATA_PROFILE, OCC["15-2051.00"])
    chef = score_occupation(DATA_PROFILE, OCC["35-1011.00"])
    assert ds.fit > chef.fit


def test_same_input_same_output():
    assert run_engine(DATA_PROFILE, OCC_LIST) == run_engine(DATA_PROFILE, OCC_LIST)


def test_wildcards_avoid_strong_families():
    res = assign_tiers([score_occupation(DATA_PROFILE, o) for o in OCC_LIST])
    strong_fams = {r.family for r in res if r.tier == "strong"}
    assert all(r.family not in strong_fams for r in res if r.tier == "wildcard")


def test_no_skills_profile_still_returns_tiers():
    res = assign_tiers([score_occupation(NO_SKILLS_PROFILE, o) for o in OCC_LIST])
    assert any(r.tier for r in res)


def test_flat_interest_no_skills_profile_does_not_crash():
    scored = [score_occupation(FLAT_NO_SKILLS_PROFILE, o) for o in OCC_LIST]
    assert all(s.components.interest == 0.5 for s in scored)
    assert all(s.components.work_style == 0.5 for s in scored)
    res = run_engine(FLAT_NO_SKILLS_PROFILE, OCC_LIST)
    assert all(r.tier is not None for r in res if not r.dismissed)
    assert all(0.0 <= r.confidence <= 1.0 for r in scored)


def test_angles_stay_in_family_sector():
    for r in place(assign_tiers([score_occupation(DATA_PROFILE, o) for o in OCC_LIST])):
        i = FAMILIES.index(r.family)
        assert i * 45 + 6 <= r.angle <= (i + 1) * 45 - 6


def test_confidence_blends_matched_ratio():
    assert score_occupation(DATA_PROFILE, OCC_DS).confidence == 0.9167
    assert score_occupation(NO_SKILLS_PROFILE, OCC_DS).confidence == 0.5


def test_confidence_all_unmatched_is_half():
    profile = dataclasses.replace(DATA_PROFILE, total_skills=4, matched_skills=0)
    assert score_occupation(profile, OCC_DS).confidence == 0.5


def test_no_skills_gives_zero_skill_component():
    assert score_occupation(NO_SKILLS_PROFILE, OCC_DS).components.skills == 0.0


def test_missing_work_styles_is_neutral():
    empty = dataclasses.replace(OCC_DS, work_styles={})
    assert score_occupation(DATA_PROFILE, empty).components.work_style == 0.5


def test_no_tech_list_skills_equals_element_coverage():
    no_tech = dataclasses.replace(OCC_DS, tech_examples=frozenset())
    with_tech = score_occupation(DATA_PROFILE, OCC_DS).components.skills
    without = score_occupation(DATA_PROFILE, no_tech).components.skills
    assert without != with_tech
    assert 0.0 <= without <= 1.0


def test_no_qualifying_elements_gives_zero_coverage():
    weak = dataclasses.replace(OCC_DS, elements={"2.B.3.e": (2.9, None)}, tech_examples=frozenset())
    assert score_occupation(DATA_PROFILE, weak).components.skills == 0.0


def test_caps_hold_and_tiers_are_ordered():
    res = run_engine(DATA_PROFILE, OCC_LIST)
    tiered = [r for r in res if r.tier]
    for tier, cap in config.CAPS.items():
        assert sum(1 for r in tiered if r.tier == tier) <= cap
    order = {"strong": 0, "stretch": 1, "wildcard": 2}
    keys = [(order[r.tier], -r.fit, r.code) for r in tiered]
    assert keys == sorted(keys)


def test_cap_cut_does_not_fall_through_to_lower_tier():
    fams = FAMILIES
    rows = [_scored(f"1{i}-0000.00", fams[i], 0.9 - i * 0.01, 0.9, skills=0.9) for i in range(5)]
    res = assign_tiers(rows)
    assert [r.code for r in res] == [r.code for r in rows[:3]]
    assert all(r.tier == "strong" for r in res)


def test_dismissed_excluded_from_tiers_and_appended():
    a = _scored("11-0001.00", FAMILIES[0], 0.9, 0.9, skills=0.9)
    b = _scored("11-0002.00", FAMILIES[1], 0.8, 0.9, skills=0.9, dismissed=True)
    res = assign_tiers([b, a])
    assert [(r.code, r.tier) for r in res] == [("11-0001.00", "strong"), ("11-0002.00", None)]


def test_ring_bands_and_single_member_inner_edge():
    res = run_engine(DATA_PROFILE, OCC_LIST)
    bands = {"strong": (0.0, 0.33), "stretch": (0.34, 0.66), "wildcard": (0.67, 1.0)}
    for r in res:
        if r.tier:
            lo, hi = bands[r.tier]
            assert lo <= r.ring <= hi
    single = place([_scored("11-0001.00", FAMILIES[0], 0.9, 0.9, tier="stretch")])[0]
    assert single.ring == 0.34
    assert single.angle == 22.5


def test_place_leaves_untiered_alone():
    out = place([_scored("11-0001.00", FAMILIES[0], 0.5, 0.5)])[0]
    assert (out.ring, out.angle) == (0.0, 0.0)


def test_constellations_pairs():
    rows = [_scored(c, FAMILIES[0], 0.5, 0.5, tier="strong") for c in ("b", "a", "c")]
    ev = {"a": {"1", "2", "3"}, "b": {"1", "2", "3", "4"}, "c": {"1"}}
    assert constellations(rows, ev) == [("a", "b")]


def test_outputs_rounded():
    for r in run_engine(DATA_PROFILE, OCC_LIST):
        assert r.fit == round(r.fit, 4)
        assert r.ring == round(r.ring, 4)


def test_pearson_negative_correlation_scores_low():
    opposite = {"R": 7, "I": 1, "A": 7, "S": 7, "E": 7, "C": 1}
    assert interest_component(opposite, OCC_DS.interests) < 0.3
    assert interest_component(OCC_DS.interests, OCC_DS.interests) == pytest.approx(1.0)
