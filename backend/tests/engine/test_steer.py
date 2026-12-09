from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app.engine import config
from app.engine.families import FAMILIES
from app.engine.score import Components, Scored, assign_tiers
from app.engine.steer import apply_steering
from app.schemas.engine import SteerAction

T = datetime(2026, 12, 6, tzinfo=UTC)
COMPUTING, ENGINEERING, HEALTH = FAMILIES[0], FAMILIES[1], FAMILIES[2]


def _s(code: str, family: str, fit: float, *, skills: float = 1.0, interest: float = 1.0) -> Scored:
    return Scored(
        code=code,
        family=family,
        fit=fit,
        components=Components(interest=interest, skills=skills, work_style=0.6),
        tier=None,
        confidence=0.9,
    )


# Six careers clear the strong thresholds, so the strong cap cuts the lowest of them when
# it is below six; the remaining one is weaker and sits in another family.
SCORED = [
    _s("15-2051.00", COMPUTING, 0.90),
    _s("15-1252.00", COMPUTING, 0.85),
    _s("17-2061.00", ENGINEERING, 0.80),
    _s("17-2071.00", ENGINEERING, 0.70),
    _s("29-1141.00", HEALTH, 0.65),
    _s("29-1171.00", HEALTH, 0.60),
    _s("19-2012.00", ENGINEERING, 0.30, skills=0.1, interest=0.3),
]
STRONG_CODES = [r.code for r in assign_tiers(SCORED) if r.tier == "strong"]


def _act(code: str, action: str) -> SteerAction:
    return SteerAction(code=code, action=action, at=T)


def _get(rows: list[Scored], code: str) -> Scored:
    return next(r for r in rows if r.code == code)


def test_the_strong_tier_is_not_empty():
    # Guards the tests below against passing vacuously.
    qualifying = [r for r in SCORED if r.components.skills == 1.0]
    assert len(qualifying) > config.CAPS["strong"]  # the cap really cuts
    assert len(STRONG_CODES) == config.CAPS["strong"]


def test_dismissing_all_strong_keeps_next_best_visible():
    res = apply_steering(SCORED, [_act(c, "less") for c in STRONG_CODES])
    tiers = assign_tiers(res)
    assert any(r.tier == "strong" for r in tiers if not r.dismissed)
    assert {r.code for r in res if r.dismissed} == set(STRONG_CODES)
    # Nothing disappears: the dismissed careers are still returned, untiered.
    assert {r.code for r in tiers if r.dismissed} == set(STRONG_CODES)
    assert all(r.tier is None for r in tiers if r.dismissed)


def test_restore_undoes_dismissal():
    res = apply_steering(SCORED, [_act("15-2051.00", "less"), _act("15-2051.00", "restore")])
    assert not _get(res, "15-2051.00").dismissed


def test_restore_does_not_undo_the_family_damping():
    res = apply_steering(SCORED, [_act("15-2051.00", "less"), _act("15-2051.00", "restore")])
    assert _get(res, "15-2051.00").fit == round(0.90 * 0.92, 4)
    assert _get(res, "15-1252.00").fit == round(0.85 * 0.92, 4)


def test_more_boosts_the_whole_family_of_the_target():
    res = apply_steering(SCORED, [_act("17-2061.00", "more")])
    assert _get(res, "17-2061.00").fit == round(0.80 * 1.10, 4)
    assert _get(res, "17-2071.00").fit == round(0.70 * 1.10, 4)
    assert _get(res, "19-2012.00").fit == round(0.30 * 1.10, 4)
    assert _get(res, "15-2051.00").fit == 0.90  # another family: untouched
    assert not any(r.dismissed for r in res)


def test_less_dismisses_only_the_target_and_damps_its_family():
    res = apply_steering(SCORED, [_act("17-2061.00", "less")])
    assert [r.code for r in res if r.dismissed] == ["17-2061.00"]
    assert _get(res, "17-2061.00").fit == round(0.80 * 0.92, 4)  # the target is damped too
    assert _get(res, "17-2071.00").fit == round(0.70 * 0.92, 4)
    assert _get(res, "29-1141.00").fit == 0.65


def test_fit_is_clamped_to_one():
    res = apply_steering(SCORED, [_act("15-2051.00", "more")] * 3)
    assert _get(res, "15-2051.00").fit == 1.0
    assert all(0.0 <= r.fit <= 1.0 for r in res)


def test_fit_is_rounded_to_four_places_after_each_action():
    odd = [_s("15-2051.00", COMPUTING, 0.1234)]
    res = apply_steering(odd, [_act("15-2051.00", "more")])
    assert res[0].fit == round(0.1234 * 1.10, 4)
    twice = apply_steering(odd, [_act("15-2051.00", "more")] * 2)
    assert twice[0].fit == round(round(0.1234 * 1.10, 4) * 1.10, 4)


def test_unknown_code_is_ignored():
    res = apply_steering(SCORED, [_act("99-9999.00", "less"), _act("99-9999.00", "more")])
    assert res == SCORED


def test_input_is_never_mutated():
    before = [(r.code, r.fit, r.dismissed) for r in SCORED]
    out = apply_steering(SCORED, [_act("15-2051.00", "less"), _act("17-2061.00", "more")])
    assert [(r.code, r.fit, r.dismissed) for r in SCORED] == before
    assert all(a is not b for a, b in zip(out, SCORED, strict=True))


def test_replay_is_a_pure_function_of_the_action_list():
    actions = [
        _act("15-2051.00", "less"),
        _act("17-2061.00", "more"),
        _act("15-2051.00", "restore"),
    ]
    assert apply_steering(SCORED, actions) == apply_steering(SCORED, actions)


def test_the_order_of_the_input_is_kept():
    res = apply_steering(SCORED, [_act("29-1141.00", "more")])
    assert [r.code for r in res] == [r.code for r in SCORED]


@pytest.mark.parametrize("action", ["more", "less"])
def test_steering_keeps_the_skills_led_entry(action):
    crowd = [_s(f"bg{i:03d}", HEALTH, 0.1, skills=0.2, interest=0.0) for i in range(60)]
    led = [
        replace(_s(code, COMPUTING, 0.5, skills=0.9, interest=0.6), skills_door=True)
        for code in ("k1", "k2")
    ]
    res = {r.code: r for r in assign_tiers(apply_steering([*crowd, *led], [_act("k1", action)]))}
    assert res["k1"].entry == res["k2"].entry == "skills"
    assert res["k2"].tier == "stretch"
