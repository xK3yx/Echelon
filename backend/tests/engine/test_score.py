import dataclasses
import gzip
import json
import random
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.engine import config
from app.engine.families import FAMILIES
from app.engine.normalise import NormalisedSkill
from app.engine.score import (
    Components,
    Scored,
    _is_stretch,
    _is_strong,
    _is_wildcard,
    assign_tiers,
    constellations,
    interest_component,
    occupation_coverage,
    occupation_from_snapshot,
    place,
    profile_from_normalised,
    run_engine,
    score_occupation,
    skills_component,
    user_relevance,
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


def test_wildcards_avoid_strong_families_non_vacuous(monkeypatch):
    monkeypatch.setitem(config.STRONG, "skills_min", 0.3)
    res = assign_tiers([score_occupation(DATA_PROFILE, o) for o in OCC_LIST])
    strong_fams = {r.family for r in res if r.tier == "strong"}
    assert strong_fams
    assert all(r.family not in strong_fams for r in res if r.tier == "wildcard")


def test_no_skills_profile_still_returns_tiers():
    res = assign_tiers([score_occupation(NO_SKILLS_PROFILE, o) for o in OCC_LIST])
    assert any(r.tier for r in res)


def test_flat_interest_no_skills_profile_does_not_crash():
    scored = [score_occupation(FLAT_NO_SKILLS_PROFILE, o) for o in OCC_LIST]
    assert all(s.components.interest == 0.5 for s in scored)
    assert all(s.components.work_style == 0.5 for s in scored)
    assert all(0.0 <= s.confidence <= 1.0 for s in scored)
    # At the starting config nothing clears the interest minimums.
    assert run_engine(FLAT_NO_SKILLS_PROFILE, OCC_LIST) == []


def test_angles_stay_in_family_sector():
    for r in place(assign_tiers([score_occupation(DATA_PROFILE, o) for o in OCC_LIST])):
        if not r.tier:
            continue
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


def test_skills_blend_coverage_and_relevance_with_and_without_tech():
    rel = {i: im for i, (im, _) in OCC_DS.elements.items() if im >= 3.0}
    element = sum(im for i, im in rel.items() if i in DATA_PROFILE.element_ids) / sum(rel.values())
    shared = len(DATA_PROFILE.tech_examples & OCC_DS.tech_examples)
    assert shared >= 1
    tech = min(1.0, shared / min(5, len(OCC_DS.tech_examples)))
    no_tech = dataclasses.replace(OCC_DS, tech_examples=frozenset())
    without = score_occupation(DATA_PROFILE, no_tech).components.skills
    with_tech = score_occupation(DATA_PROFILE, OCC_DS).components.skills
    # skills is the even blend of occupation coverage and user relevance (SKILLS_BLEND = 0.5)
    relevance = sum(
        (OCC_DS.elements[i][0] - 1) / 4
        for i in DATA_PROFILE.element_ids
        if i in OCC_DS.elements and OCC_DS.elements[i][0] >= 3.0
    ) / len(DATA_PROFILE.element_ids)
    assert without == round(0.5 * element + 0.5 * relevance, 4)
    assert with_tech == round(0.5 * (0.8 * element + 0.2 * tech) + 0.5 * relevance, 4)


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
    cap = config.CAPS["strong"]
    rows = [
        _scored(f"1{i}-0000.00", FAMILIES[i], 0.9 - i * 0.01, 1.0, skills=1.0)
        for i in range(cap + 2)
    ]
    res = assign_tiers(rows)
    shown = [r for r in res if r.tier]
    assert [r.code for r in shown] == [r.code for r in rows[:cap]]
    assert all(r.tier == "strong" for r in shown)
    # The cut careers are not shown as Stretch or Wildcard; they wait in Stretch's reserve.
    assert [(r.code, r.tier, r.reserve) for r in res[cap:]] == [
        (r.code, None, "stretch") for r in rows[cap:]
    ]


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


F, G = FAMILIES[0], FAMILIES[1]


EPS = 1e-4
_STRONG, _STRETCH, _WILD = config.STRONG, config.STRETCH, config.WILDCARD


def _strong(code, fam, fit):
    return _scored(code, fam, fit, 1.0, skills=1.0)


def _stretch(code, fam, fit):
    # Skills strictly between the stretch floor and the strong floor.
    skills = (config.STRETCH["skills_min"] + config.STRONG["skills_min"]) / 2
    assert config.STRETCH["skills_min"] < skills < config.STRONG["skills_min"]
    return _scored(code, fam, fit, 1.0, skills=skills, ws=0.0)


def _wild(code, fam, fit):
    return _scored(code, fam, fit, 1.0, skills=0.0, ws=1.0)


def _tiers(rows):
    return {r.code: r.tier for r in assign_tiers(rows)}


def _families(n):
    assert len(FAMILIES) >= n
    return FAMILIES[:n]


def test_wildcard_in_strong_family_is_dropped():
    t = _tiers([_strong("s", F, 0.9), _wild("wf", F, 0.6), _wild("wg", G, 0.5)])
    assert t["s"] == "strong"
    assert t["wg"] == "wildcard"
    assert "wf" not in t or t["wf"] is None
    assert [r.code for r in assign_tiers([_strong("s", F, 0.9), _wild("wf", F, 0.6)])] == ["s"]


def test_cap_cut_strong_does_not_exclude_its_family():
    cap = config.CAPS["strong"]
    fams = _families(cap + 1)
    rows = [_strong(f"s{i}", fams[i], 0.9 - i * 0.01) for i in range(cap + 1)]
    # The last strong career is cut by the cap; a wildcard in its family survives.
    rows.append(_wild("w", fams[cap], 0.5))
    t = _tiers(rows)
    assert t.get(f"s{cap}") is None
    assert t["w"] == "wildcard"


def test_strong_cap_bites_and_drops_lowest_fit_then_code():
    cap = config.CAPS["strong"]
    codes = [chr(ord("a") + i) for i in range(cap)]  # cap tied careers + one clear winner
    rows = [_strong(c, (F, G)[i % 2], 0.8) for i, c in enumerate(reversed(codes))]
    rows.append(_strong("z", F, 0.95))
    res = [r for r in assign_tiers(rows) if r.tier]
    # Cap+1 candidates: the winner and cap tied at 0.8; the tied one with the last code goes.
    assert [r.code for r in res] == ["z", *codes[: cap - 1]]


def test_stretch_cap_bites():
    cap = config.CAPS["stretch"]
    fams = _families(cap + 1)
    rows = [_stretch(f"x{i}", fams[i], 0.7 - i * 0.01) for i in range(cap + 1)]
    res = [r for r in assign_tiers(rows) if r.tier]
    assert [r.code for r in res] == [f"x{i}" for i in range(cap)]
    assert all(r.tier == "stretch" for r in res)


def test_wildcard_cap_bites_and_the_cut_is_not_shown():
    cap = config.CAPS["wildcard"]
    fams = _families(cap + 1)
    rows = [_wild(f"w{i}", fams[i], 0.6 - i * 0.01) for i in range(cap + 1)]
    res = [r for r in assign_tiers(rows) if r.tier]
    assert [r.code for r in res] == [f"w{i}" for i in range(cap)]


def test_stretch_beats_wildcard_at_skills_boundary():
    floor, ceiling = config.STRETCH["skills_min"], config.WILDCARD["skills_max"]
    assert floor <= ceiling  # the tiers overlap here, so stretch must win the tie
    interest = max(config.STRETCH["interest_min"], config.WILDCARD["interest_min"])
    ws = max(config.WILDCARD["work_style_min"], 0.0)
    row = _scored("e", F, 0.7, interest, skills=floor, ws=ws)
    assert assign_tiers([row])[0].tier == "stretch"
    row2 = _scored("e", F, 0.7, interest, skills=floor - EPS, ws=ws)
    assert assign_tiers([row2])[0].tier == "wildcard"


def test_strong_thresholds_are_inclusive():
    s, st = config.STRONG, config.STRETCH
    assert st["skills_min"] <= s["skills_min"] - EPS and st["interest_min"] <= s["interest_min"]
    i, k = s["interest_min"], s["skills_min"]
    assert _tiers([_scored("a", F, 0.8, i, skills=k, ws=0.0)]) == {"a": "strong"}
    assert _tiers([_scored("a", F, 0.8, i, skills=k - EPS, ws=0.0)]) == {"a": "stretch"}
    below = _tiers([_scored("a", F, 0.8, i - EPS, skills=k, ws=0.0)])
    assert below.get("a") != "strong"


def test_stretch_and_wildcard_thresholds_are_inclusive():
    st, w = config.STRETCH, config.WILDCARD
    assert st["skills_min"] <= config.STRONG["skills_min"] - EPS
    i, k = st["interest_min"], st["skills_min"]
    assert _tiers([_scored("a", F, 0.8, i, skills=k, ws=0.0)]) == {"a": "stretch"}
    assert _tiers([_scored("a", F, 0.8, i, skills=k - EPS, ws=0.0)]) == {}
    wi, wws = w["interest_min"], w["work_style_min"]
    assert _tiers([_scored("a", F, 0.8, wi, skills=0.0, ws=wws)]) == {"a": "wildcard"}
    assert _tiers([_scored("a", F, 0.8, wi - EPS, skills=0.0, ws=wws)]) == {}
    assert _tiers([_scored("a", F, 0.8, wi, skills=0.0, ws=wws - EPS)]) == {}


def test_tier_rules_hold_under_other_thresholds(monkeypatch):
    """The rules are not tied to the calibrated numbers: patch a different config."""
    monkeypatch.setattr(config, "STRONG", {"skills_min": 0.55, "interest_min": 0.65})
    monkeypatch.setattr(config, "STRETCH", {"interest_min": 0.65, "skills_min": 0.25})
    monkeypatch.setattr(
        config, "WILDCARD", {"interest_min": 0.70, "work_style_min": 0.70, "skills_max": 0.25}
    )
    monkeypatch.setattr(config, "CAPS", {"strong": 3, "stretch": 4, "wildcard": 3})
    assert _tiers([_scored("a", F, 0.8, 0.65, skills=0.55)]) == {"a": "strong"}
    assert _tiers([_scored("a", F, 0.8, 0.65, skills=0.5499)]) == {"a": "stretch"}
    assert _tiers([_scored("a", F, 0.8, 0.6499, skills=0.55)]) == {}
    assert _tiers([_scored("a", F, 0.8, 0.70, skills=0.2499, ws=0.70)]) == {"a": "wildcard"}
    rows = [_strong(f"s{i}", FAMILIES[i], 0.9 - i * 0.01) for i in range(4)]
    assert [r.code for r in assign_tiers(rows) if r.tier] == ["s0", "s1", "s2"]


def test_shuffled_input_gives_same_output():
    base = run_engine(DATA_PROFILE, OCC_LIST)
    shuffled = OCC_LIST[:]
    random.Random(7).shuffle(shuffled)
    assert run_engine(DATA_PROFILE, shuffled) == base


def test_ring_is_linear_within_band_and_equal_fits_share_inner_edge():
    rows = [
        _scored("a", F, 0.9, 0.5, tier="strong"),
        _scored("b", F, 0.6, 0.5, tier="strong"),
        _scored("c", F, 0.3, 0.5, tier="strong"),
    ]
    assert [r.ring for r in place(rows)] == [0.0, 0.165, 0.33]
    tied = [_scored(c, F, 0.5, 0.5, tier="wildcard") for c in "ab"]
    assert [r.ring for r in place(tied)] == [0.67, 0.67]


def test_angle_order_interest_desc_then_code():
    rows = [
        _scored("c", F, 0.5, 0.5, tier="strong"),
        _scored("b", F, 0.5, 0.5, tier="strong"),
        _scored("a", F, 0.5, 0.9, tier="strong"),
        _scored("z", F, 0.5, 0.1, tier="strong"),
    ]
    out = {r.code: r.angle for r in place(rows)}
    assert out == {"a": 6.0, "b": 17.0, "c": 28.0, "z": 39.0}


# --- B1: blended skills score ---


def _occ(elements, tech=frozenset(), zone=3):
    return dataclasses.replace(OCC_DS, elements=elements, tech_examples=tech, job_zone=zone)


def _prof(element_ids, **kw):
    return dataclasses.replace(DATA_PROFILE, element_ids=frozenset(element_ids), **kw)


def test_user_relevance_hand_built():
    occ = _occ({"a": (5.0, None), "b": (3.0, None), "c": (2.9, None), "d": (1.0, None)})
    # a -> (5-1)/4 = 1.0, b -> 0.5, c below the 3.0 floor -> 0, missing -> 0
    assert user_relevance(_prof({"a"}), occ) == 1.0
    assert user_relevance(_prof({"b"}), occ) == 0.5
    assert user_relevance(_prof({"c"}), occ) == 0.0
    assert user_relevance(_prof({"d"}), occ) == 0.0
    assert user_relevance(_prof({"zzz"}), occ) == 0.0
    assert user_relevance(_prof({"a", "b", "c", "zzz"}), occ) == pytest.approx((1.0 + 0.5) / 4)


def test_user_relevance_empty_profile_is_zero():
    assert user_relevance(_prof(set()), OCC_DS) == 0.0


def test_skills_component_is_even_blend():
    assert config.SKILLS_BLEND == 0.5
    expected = 0.5 * occupation_coverage(DATA_PROFILE, OCC_DS) + 0.5 * user_relevance(
        DATA_PROFILE, OCC_DS
    )
    assert skills_component(DATA_PROFILE, OCC_DS) == pytest.approx(expected)
    assert user_relevance(DATA_PROFILE, OCC_DS) != occupation_coverage(DATA_PROFILE, OCC_DS)


def test_skills_component_blend_zero_is_old_coverage(monkeypatch):
    monkeypatch.setattr(config, "SKILLS_BLEND", 0.0)
    assert skills_component(DATA_PROFILE, OCC_DS) == occupation_coverage(DATA_PROFILE, OCC_DS)
    monkeypatch.setattr(config, "SKILLS_BLEND", 1.0)
    assert skills_component(DATA_PROFILE, OCC_DS) == user_relevance(DATA_PROFILE, OCC_DS)


# --- B2: education gate on Strong ---


def _gate_occ(zone):
    # every element is rated 5, so a profile that has them all gets skills 1.0
    return _occ({"a": (5.0, None)}, zone=zone)


def _gate_profile(level):
    # interest equals the occupation's, so interest is 1.0 (Pearson 1)
    return dataclasses.replace(
        DATA_PROFILE,
        riasec=dict(_gate_occ(3).interests),
        element_ids=frozenset({"a"}),
        education_level=level,
    )


def _gate_tier(level, zone):
    occ = _gate_occ(zone)
    s = score_occupation(_gate_profile(level), occ)
    assert s.components.interest >= config.STRONG["interest_min"]
    assert s.components.skills >= config.STRONG["skills_min"]
    tiered = assign_tiers([s])
    return tiered[0].tier if tiered else None


def test_zone5_is_stretch_for_diploma_and_strong_for_masters():
    assert _gate_tier("diploma", 5) == "stretch"
    assert _gate_tier("masters", 5) == "strong"


def test_gate_does_not_change_fit_or_components():
    occ = _gate_occ(5)
    gated = score_occupation(_gate_profile("diploma"), occ)
    free = score_occupation(_gate_profile("masters"), occ)
    assert gated.strong_allowed is False and free.strong_allowed is True
    assert (gated.fit, gated.components) == (free.fit, free.components)


def test_no_education_level_is_never_gated():
    for zone in range(1, 6):
        assert score_occupation(_gate_profile(None), _gate_occ(zone)).strong_allowed is True
    assert _gate_tier(None, 5) == "strong"


@pytest.mark.parametrize("level,max_zone", sorted(config.EDUCATION_MAX_ZONE.items()))
def test_education_zone_boundaries(level, max_zone):
    assert config.EDUCATION_MAX_ZONE == {
        "high_school": 3,
        "diploma": 4,
        "bachelors": 4,
        "masters": 5,
        "phd": 5,
    }
    at = score_occupation(_gate_profile(level), _gate_occ(max_zone))
    assert at.strong_allowed is True
    if max_zone < 5:
        above = score_occupation(_gate_profile(level), _gate_occ(max_zone + 1))
        assert above.strong_allowed is False


def test_gated_career_stays_out_of_strong_after_more_steer():
    from app.engine.steer import apply_steering
    from app.schemas.engine import SteerAction

    occ = _gate_occ(5)
    s = score_occupation(_gate_profile("diploma"), occ)
    steered = apply_steering([s], [SteerAction(code=s.code, action="more", at=datetime.now(UTC))])
    assert all(r.strong_allowed is False for r in steered)
    assert [r.tier for r in assign_tiers(steered)] == ["stretch"]


# --- D: careers cut by a cap go to a reserve ---


def _reserve(rows):
    return {r.code: r.reserve for r in assign_tiers(rows) if r.reserve}


def test_strong_overflow_goes_to_the_stretch_reserve():
    cap = config.CAPS["strong"]
    rows = [_strong(f"s{i}", F, 0.9 - i * 0.01) for i in range(cap + 1)]
    res = assign_tiers(rows)
    cut = next(r for r in res if r.code == f"s{cap}")
    assert cut.tier is None and cut.reserve == "stretch"
    assert [r.code for r in res if r.tier == "strong"] == [f"s{i}" for i in range(cap)]


def test_stretch_overflow_goes_to_the_stretch_reserve():
    cap = config.CAPS["stretch"]
    rows = [_stretch(f"x{i}", F, 0.7 - i * 0.01) for i in range(cap + 2)]
    assert _reserve(rows) == {f"x{cap}": "stretch", f"x{cap + 1}": "stretch"}


def test_strong_and_stretch_overflow_are_ranked_together_by_fit_then_code():
    sc, tc = config.CAPS["strong"], config.CAPS["stretch"]
    rows = [_strong(f"s{i}", F, 0.9 - i * 0.01) for i in range(sc + 2)]
    rows += [_stretch(f"x{i}", F, 0.6 - i * 0.01) for i in range(tc + 2)]
    # a stretch overflow that out-ranks a strong overflow, and a tie broken by code
    rows.append(_stretch("x-hi", F, 0.9 - (sc + 1) * 0.01 + 0.005))
    res = assign_tiers(rows)
    reserve = [r for r in res if r.reserve == "stretch"]
    assert [(-r.fit, r.code) for r in reserve] == sorted((-r.fit, r.code) for r in reserve)
    assert {r.code for r in reserve} >= {f"s{sc}", f"s{sc + 1}", f"x{tc}", f"x{tc + 1}"}


def test_wildcard_overflow_goes_to_the_wildcard_reserve():
    cap = config.CAPS["wildcard"]
    fams = _families(cap + 2)
    rows = [_wild(f"w{i}", fams[i], 0.6 - i * 0.01) for i in range(cap + 2)]
    assert _reserve(rows) == {f"w{cap}": "wildcard", f"w{cap + 1}": "wildcard"}


def test_a_wildcard_excluded_by_the_family_rule_is_in_no_reserve():
    cap = config.CAPS["wildcard"]
    fams = _families(cap + 2)
    rows = [_strong("s", F, 0.9), _wild("wf", F, 0.6)]
    rows += [_wild(f"w{i}", fams[i + 1], 0.5 - i * 0.01) for i in range(cap + 1)]
    res = {r.code: r for r in assign_tiers(rows)}
    assert "wf" not in res
    assert res[f"w{cap}"].reserve == "wildcard"


def test_dismissed_rows_are_in_no_reserve():
    cap = config.CAPS["strong"]
    rows = [_strong(f"s{i}", F, 0.9 - i * 0.01) for i in range(cap + 1)]
    rows.append(_scored("d", F, 0.95, 1.0, skills=1.0, dismissed=True))
    res = {r.code: r for r in assign_tiers(rows)}
    assert res["d"].tier is None and res["d"].reserve is None


def test_output_order_is_shown_then_stretch_reserve_then_wildcard_reserve_then_dismissed():
    sc, wc = config.CAPS["strong"], config.CAPS["wildcard"]
    fams = _families(wc + 2)
    rows = [_strong(f"s{i}", FAMILIES[-1], 0.9 - i * 0.01) for i in range(sc + 1)]
    rows += [_wild(f"w{i}", fams[i], 0.6 - i * 0.01) for i in range(wc + 1)]
    rows.append(_scored("d", F, 0.5, 0.5, dismissed=True))
    kinds = [(r.tier, r.reserve) for r in assign_tiers(rows)]
    assert kinds == (
        [("strong", None)] * sc
        + [("wildcard", None)] * wc
        + [(None, "stretch"), (None, "wildcard"), (None, None)]
    )


def test_reserve_rows_are_never_tiered_and_are_left_unplaced():
    cap = config.CAPS["stretch"]
    rows = [_stretch(f"x{i}", F, 0.7 - i * 0.01) for i in range(cap + 2)]
    for r in place(assign_tiers(rows)):
        assert (r.tier is None) != (r.reserve is None)
        if r.reserve:
            assert (r.ring, r.angle) == (0.0, 0.0)


def _passes_a_rule(s, strong_families):
    c = s.components
    return (
        (_is_strong(c) and s.strong_allowed)
        or _is_stretch(c)
        or (_is_wildcard(c) and s.family not in strong_families)
    )


def _random_rows(seed, n=60):
    rng = random.Random(seed)
    return [
        Scored(
            code=f"c{i:03d}",
            family=rng.choice(FAMILIES),
            fit=round(rng.random(), 4),
            components=Components(rng.random(), rng.random() * 0.5, rng.random()),
            tier=None,
            confidence=1.0,
            dismissed=rng.random() < 0.1,
            strong_allowed=rng.random() < 0.7,
        )
        for i in range(n)
    ]


@pytest.mark.parametrize("seed", range(8))
def test_every_career_that_passes_a_rule_is_shown_or_in_a_reserve(seed):
    rows = _random_rows(seed)
    res = assign_tiers(rows)
    shown = {r.code for r in res if r.tier}
    reserve = {r.code for r in res if r.reserve}
    assert not shown & reserve
    # Computed independently of assign_tiers: the shown Strong families come from the three
    # best-fitting careers that pass the Strong rule and the gate.
    live = [s for s in rows if not s.dismissed]
    strong = sorted(
        (s for s in live if _is_strong(s.components) and s.strong_allowed),
        key=lambda s: (-s.fit, s.code),
    )[: config.CAPS["strong"]]
    strong_families = {s.family for s in strong}
    passing = {s.code for s in live if _passes_a_rule(s, strong_families)}
    assert passing, "the generated rows must pass some rule"
    assert passing == shown | reserve
    assert len(passing) > len(shown), "the caps must bite for this check to mean anything"


# --- G1: the skills-led door into Stretch ---


def _crowd(n):
    """Careers that raise the percentile bar but pass no tier rule (interest 0)."""
    return [_scored(f"bg{i:03d}", F, 0.1, 0.0, skills=0.2, ws=0.0) for i in range(n)]


def _door(code, fit, *, skills=0.9, interest=0.6):
    return dataclasses.replace(
        _scored(code, F, fit, interest, skills=skills, ws=0.0), skills_door=True
    )


def _by(rows):
    return {r.code: r for r in assign_tiers(rows)}


def test_skills_led_config():
    assert config.SKILLS_LED == {"percentile": 0.95, "interest_min": 0.55, "reserved": 2}


def test_top_skills_and_moderate_interest_enters_stretch_as_skills_led():
    above = [_scored(f"hi{i}", F, 0.1, 0.0, skills=0.95, ws=0.0) for i in range(3)]
    # 96 of 100 careers score below the target on skills
    res = _by([*_crowd(96), *above, _door("t", 0.7)])
    assert (res["t"].tier, res["t"].entry) == ("stretch", "skills")


def test_the_skills_door_needs_the_percentile_and_the_interest_floor():
    above = [_scored(f"hi{i}", F, 0.1, 0.0, skills=0.95, ws=0.0) for i in range(6)]
    assert "t" not in _by([*_crowd(93), *above, _door("t", 0.7)])  # 93rd percentile
    floor = config.SKILLS_LED["interest_min"]
    assert "t" not in _by([*_crowd(99), _door("t", 0.7, interest=floor - EPS)])
    assert _by([*_crowd(99), _door("t", 0.7, interest=floor)])["t"].tier == "stretch"


def test_only_the_reserved_number_of_skills_led_careers_is_shown():
    interest_led = [_stretch(f"x{i}", F, 0.7 - i * 0.01) for i in range(5)]
    led = [_door(f"k{i}", 0.5 - i * 0.01) for i in range(4)]
    res = _by([*_crowd(200), *interest_led, *led])
    shown = [r for r in res.values() if r.tier == "stretch"]
    assert sorted(r.code for r in shown) == ["k0", "k1", "x0", "x1"]
    assert {(res[c].reserve, res[c].entry) for c in ("k2", "k3")} == {("stretch", "skills")}
    assert res["x2"].reserve == "stretch" and res["x2"].entry == "interest"


def test_unused_reserved_places_go_to_interest_led_careers():
    interest_led = [_stretch(f"x{i}", F, 0.7 - i * 0.01) for i in range(5)]
    one = _by([*_crowd(200), *interest_led, _door("k0", 0.5)])
    assert sorted(c for c, r in one.items() if r.tier) == ["k0", "x0", "x1", "x2"]
    none = _by([*_crowd(200), *interest_led])
    assert sorted(c for c, r in none.items() if r.tier) == ["x0", "x1", "x2", "x3"]
    assert all(r.entry == "interest" for r in none.values())


def test_a_skills_led_career_is_never_strong():
    res = assign_tiers([*_crowd(99), _door("t", 0.9, skills=1.0)])
    assert [(r.tier, r.entry) for r in res] == [("stretch", "skills")]


def test_a_career_that_passes_the_interest_rules_stays_interest_led():
    res = _by([*_crowd(99), _door("t", 0.9, skills=1.0, interest=1.0)])
    assert (res["t"].tier, res["t"].entry) == ("strong", "interest")


def test_a_dismissed_skills_led_career_keeps_its_entry():
    row = dataclasses.replace(_door("t", 0.7), dismissed=True)
    assert _by([*_crowd(99), row])["t"].entry == "skills"


@pytest.fixture
def wide_door(monkeypatch):
    """Everything with any skills fit passes the door; nothing is interest-led."""
    monkeypatch.setattr(
        config, "SKILLS_LED", {"percentile": 0.0, "interest_min": 0.0, "reserved": 2}
    )
    monkeypatch.setitem(config.STRONG, "interest_min", 1.01)
    monkeypatch.setitem(config.STRETCH, "interest_min", 1.01)


def _led_codes(profile):
    return [r.code for r in run_engine(profile, OCC_LIST) if r.entry == "skills"]


def test_a_sparse_profile_gets_no_skills_led_careers(wide_door):
    assert _led_codes(DATA_PROFILE)  # the door is wide open for a full profile
    sparse = dataclasses.replace(DATA_PROFILE, total_skills=2, matched_skills=2)
    assert _led_codes(sparse) == []
    flat = dataclasses.replace(sparse, riasec=dict.fromkeys("RIASEC", 4.0))
    assert _led_codes(flat) == []


def test_a_profile_with_no_mapped_skills_gets_no_skills_led_careers(wide_door):
    # Tech overlap alone gives a skills score, but no element is mapped.
    unmapped = dataclasses.replace(DATA_PROFILE, element_ids=frozenset())
    assert any(score_occupation(unmapped, o).components.skills > 0 for o in OCC_LIST)
    assert _led_codes(unmapped) == []
    assert _led_codes(NO_SKILLS_PROFILE) == []


def test_careers_tied_at_zero_skills_do_not_pass_the_door():
    rows = [_door(f"z{i}", 0.5, skills=0.0) for i in range(5)]
    assert assign_tiers(rows) == []
    assert assign_tiers([]) == []


# ---- v2.3.3: flat interests say nothing, so Stretch fills from skills


def _aria_rows(riasec):
    from eval.freeze_skills import load_frozen
    from eval.run_eval import MIXED_FROZEN, MIXED_PERSONAS, load_personas

    snapshot = Path(__file__).resolve().parents[2] / "data" / "onet" / "onet_snapshot.json.gz"
    with gzip.open(snapshot, "rt", encoding="utf-8") as f:
        occs = [occupation_from_snapshot(o) for o in json.load(f)["occupations"]]
    aria = load_personas(MIXED_PERSONAS)[0].profile
    frozen = load_frozen(MIXED_FROZEN)
    profile = profile_from_normalised(
        riasec,
        {k: float(v) for k, v in aria.work_styles.items()},
        [NormalisedSkill(**frozen.skills[s]) for s in aria.skills],
        aria.education_level,
    )
    titles = {o.code: o.title for o in occs}
    return [(titles[r.code], r) for r in run_engine(profile, occs)]


def _aria_with(riasec):
    return [(t, r) for t, r in _aria_rows(riasec) if r.tier]


def test_all_neutral_interests_fill_stretch_from_skills():
    shown = _aria_with({a: 4.0 for a in "RIASEC"})
    assert [r.tier for _, r in shown] == ["stretch"] * 4
    assert all(r.entry == "skills" for _, r in shown)
    families = {"Computing and maths", "Engineering and science", "Business and finance"}
    assert {r.family for _, r in shown} <= families, [t for t, _ in shown]


def test_the_reason_for_a_skills_led_entry_is_carried_on_the_career():
    flat = _aria_with({a: 4.0 for a in "RIASEC"})
    assert {r.entry_reason for _, r in flat} == {"flat_interests"}
    clear = _aria_with({"R": 3.0, "I": 7.0, "A": 5.0, "S": 3.0, "E": 6.0, "C": 2.0})
    assert {r.entry_reason for _, r in clear if r.entry == "skills"} == {"skills"}
    assert {r.entry_reason for _, r in clear if r.entry == "interest"} == {None}


def test_nearly_flat_interests_also_open_the_door_without_a_floor():
    shown = _aria_with({"R": 4.0, "I": 3.0, "A": 4.0, "S": 4.0, "E": 4.0, "C": 4.0})
    led = [r for _, r in shown if r.entry == "skills"]
    assert led and min(r.components.interest for r in led) < config.SKILLS_LED["interest_min"]


def test_clear_interests_keep_the_floor_and_the_two_reserved_places():
    shown = _aria_with({"R": 3.0, "I": 7.0, "A": 5.0, "S": 3.0, "E": 6.0, "C": 2.0})
    led = [r for _, r in shown if r.entry == "skills"]
    assert len(led) == config.SKILLS_LED["reserved"]
    assert min(r.components.interest for r in led) >= config.SKILLS_LED["interest_min"]


def test_flat_interest_careers_far_below_the_education_level_come_after_the_others(monkeypatch):
    # In this data nothing the flat profile reaches is two zones under a bachelor's ceiling of 4,
    # so raise the ceiling to give the rule something to demote.
    monkeypatch.setitem(config.EDUCATION_MAX_ZONE, "bachelors", 5)
    rows = [
        r for _, r in _aria_rows({a: 4.0 for a in "RIASEC"}) if r.entry_reason == "flat_interests"
    ]
    flags = [r.below_level for r in rows]
    assert any(flags) and not all(flags)
    assert flags == sorted(flags), "demoted careers all come after the rest"
    for group in (False, True):
        fits = [r.fit for r in rows if r.below_level is group]
        assert fits == sorted(fits, reverse=True), "fit order holds within each group"


def test_other_skills_led_careers_keep_plain_fit_order():
    rows = _aria_rows({"R": 3.0, "I": 7.0, "A": 5.0, "S": 3.0, "E": 6.0, "C": 2.0})
    assert not any(r.demoted for _, r in rows)
    reserve = [r.fit for _, r in rows if r.reserve == "stretch"]
    assert reserve == sorted(reserve, reverse=True)


def test_the_level_sets_how_far_below_counts():
    from app.engine.score import _below_level

    assert _below_level(2, "bachelors") and not _below_level(3, "bachelors")
    assert not _below_level(4, "bachelors") and not _below_level(1, None)
    assert _below_level(3, "masters") and not _below_level(4, "masters")
    assert _below_level(1, "high_school") and not _below_level(2, "high_school")


# --- careers that need a much higher degree ---


def _zone5(row):
    return dataclasses.replace(row, degree_heavy=True)


def _shown_stretch(res):
    return sorted(c for c, r in res.items() if r.tier == "stretch")


def test_degree_heavy_config():
    assert config.STRETCH_MAX_DEGREE_HEAVY == 1
    assert config.DEGREE_HEAVY == {"job_zone": 5, "levels": ("high_school", "diploma")}


@pytest.mark.parametrize(
    ("level", "zone", "expected"),
    [
        ("high_school", 5, True),
        ("diploma", 5, True),
        ("diploma", 4, False),
        ("bachelors", 5, False),
        ("masters", 5, False),
        (None, 5, False),
    ],
)
def test_which_careers_need_a_much_higher_degree(level, zone, expected):
    s = score_occupation(_gate_profile(level), _gate_occ(zone))
    assert s.degree_heavy is expected


def test_stretch_shows_one_degree_heavy_career_and_keeps_the_rest_reachable():
    heavy = [_zone5(_stretch(f"h{i}", F, 0.9 - i * 0.01)) for i in range(3)]
    others = [_stretch(f"x{i}", F, 0.6 - i * 0.01) for i in range(4)]
    res = _by([*heavy, *others])
    assert _shown_stretch(res) == ["h0", "x0", "x1", "x2"]
    assert {res[c].reserve for c in ("h1", "h2", "x3")} == {"stretch"}


def test_places_stay_empty_when_only_degree_heavy_careers_are_left():
    res = _by([_zone5(_stretch(f"h{i}", F, 0.9 - i * 0.01)) for i in range(3)])
    assert _shown_stretch(res) == ["h0"]
    assert {res[c].reserve for c in ("h1", "h2")} == {"stretch"}


def test_the_limit_covers_skills_led_places_and_the_best_fit_keeps_it():
    interest_led = [_zone5(_stretch("h-int", F, 0.8))]
    interest_led += [_stretch(f"x{i}", F, 0.6 - i * 0.01) for i in range(3)]
    led = [_zone5(_door("h-led", 0.5)), _door("k0", 0.4), _door("k1", 0.3)]
    res = _by([*_crowd(200), *interest_led, *led])
    assert _shown_stretch(res) == ["h-int", "k0", "k1", "x0"]
    assert res["h-led"].reserve == "stretch"


def test_more_like_this_on_a_degree_heavy_reserve_career_still_works():
    from app.engine.steer import apply_steering
    from app.schemas.engine import SteerAction

    heavy = [_zone5(_stretch(f"h{i}", F, 0.9 - i * 0.01)) for i in range(2)]
    other = [_stretch("x0", G, 0.6)]
    more = SteerAction(code="h1", action="more", at=datetime.now(UTC))
    res = _by(apply_steering([*heavy, *other], [more]))
    assert _shown_stretch(res) == ["h0", "x0"]
    assert res["h1"].reserve == "stretch" and res["h1"].fit > 0.89
