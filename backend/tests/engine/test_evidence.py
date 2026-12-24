import dataclasses
import functools

from app.engine import evidence
from app.engine.evidence import JOB_ZONE_LABELS, build_evidence, build_learning_path
from app.engine.normalise import NormalisedSkill
from app.engine.score import profile_from_normalised
from app.schemas.engine import Gap
from app.services.courses.aggregator import CourseFetch
from app.services.courses.schemas import Course
from tests.engine.conftest import (
    DATA_PROFILE,
    ELEMENT_LOOKUP,
    EVIDENCE_DS,
    NORMALISED_DATA,
    OCC,
)
from tests.ranking import each

OCC_DS = OCC["15-2051.00"]
# The plan's call shape, with the element/work-style name lookup supplied.
build = functools.partial(build_evidence, elements=ELEMENT_LOOKUP)


BASIC = [
    "2.A.1.a", "2.A.1.b", "2.A.1.c", "2.A.1.d", "2.A.2.a", "2.A.2.b", "2.A.2.c", "2.A.2.d",
    "2.B.1.a", "2.B.1.b", "2.B.2.i", "2.B.4.e", "2.B.5.a", "2.C.7.a",
]  # fmt: skip


def _occ(**importance: float):
    """A data-science occupation with exactly these elements (ids written with underscores)."""
    elements = {k.removeprefix("e").replace("_", "."): (v, 3.0) for k, v in importance.items()}
    return dataclasses.replace(OCC_DS, elements=elements)


def _gaps(occ, normalised=()):
    return [(g.element_id, g.importance) for g in build(DATA_PROFILE, occ, list(normalised)).gaps]


def test_basic_elements_are_never_gaps():
    occ = dataclasses.replace(OCC_DS, elements={i: (4.5, 4.0) for i in BASIC})
    assert _gaps(occ) == []


def test_basic_elements_still_transfer():
    occ = _occ(e2_A_1_a=4.0, e2_B_2_i=3.8)
    skill = NormalisedSkill("problem solving", ["2.B.2.i", "2.A.1.a"], [], True)
    ev = build(DATA_PROFILE, occ, [skill])
    assert [m.element_id for m in ev.transferable] == ["2.A.1.a", "2.B.2.i"]


def test_gaps_at_importance_3_5_by_importance_then_id_and_never_what_you_have():
    occ = _occ(e2_C_1_c=4.0, e2_B_3_e=4.0, e2_B_4_g=3.5, e2_C_3_a=4.8, e2_B_4_h=3.4)
    have = NormalisedSkill("computers", ["2.C.3.a"], [], True)
    assert _gaps(occ, [have]) == [("2.B.3.e", 4.0), ("2.C.1.c", 4.0), ("2.B.4.g", 3.5)]


def test_no_more_than_six_gaps():
    occ = _occ(**{f"e2_C_4_{x}": 4.0 for x in "abcdefg"})
    assert len(_gaps(occ)) == 6


def test_fewer_than_two_strong_gaps_are_filled_to_three_from_3_0():
    occ = _occ(e2_C_1_c=4.0, e2_B_3_e=3.2, e2_B_4_g=3.0, e2_B_4_h=3.1, e2_C_3_a=2.9)
    assert _gaps(occ) == [("2.C.1.c", 4.0), ("2.B.3.e", 3.2), ("2.B.4.h", 3.1)]


def test_two_strong_gaps_are_enough():
    occ = _occ(e2_C_1_c=4.0, e2_B_3_e=3.5, e2_B_4_g=3.4)
    assert _gaps(occ) == [("2.C.1.c", 4.0), ("2.B.3.e", 3.5)]


def test_no_gap_at_all_below_3_0():
    assert _gaps(_occ(e2_C_1_c=2.9, e2_A_1_a=4.5)) == []


def test_gap_names_kind_and_level():
    occ = dataclasses.replace(OCC_DS, elements={"2.A.1.f": (4.0, None)})
    [gap] = build(DATA_PROFILE, occ, []).gaps
    assert (gap.element_name, gap.kind, gap.level_required) == ("Science", "skill", None)


def test_job_zone_label_is_onet_wording():
    ev = build(DATA_PROFILE, OCC_DS, NORMALISED_DATA)
    assert ev.job_zone == OCC_DS.job_zone
    assert ev.job_zone_label == JOB_ZONE_LABELS[OCC_DS.job_zone]
    assert JOB_ZONE_LABELS == {
        1: "Little or no preparation",
        2: "Some preparation",
        3: "Medium preparation",
        4: "Considerable preparation",
        5: "Extensive preparation",
    }


def test_transferable_one_match_per_covered_element_first_skill_wins():
    ev = build(DATA_PROFILE, OCC_DS, NORMALISED_DATA)
    covered = [i for i in OCC_DS.elements if i in DATA_PROFILE.element_ids]
    assert {m.element_id for m in ev.transferable} == set(covered)
    assert len(ev.transferable) == len(covered)
    keys = [(-m.importance, m.element_id) for m in ev.transferable]
    assert keys == sorted(keys)
    by_el = {m.element_id: m for m in ev.transferable}
    # 2.A.1.e is mapped by "statistics" (second skill) and "writing reports" (fifth).
    assert by_el["2.A.1.e"].user_skill == "statistics"
    assert by_el["2.A.1.e"].element_name == ELEMENT_LOOKUP["2.A.1.e"][0]
    assert by_el["2.B.3.e"].user_skill == "Python"
    assert by_el["2.B.3.e"].importance == OCC_DS.elements["2.B.3.e"][0]


def test_unmatched_skills_in_input_order():
    ev = build(DATA_PROFILE, OCC_DS, NORMALISED_DATA)
    assert ev.unmatched_skills == ["underwater basket weaving"]
    more = [NormalisedSkill("zzz", [], [], False), *NORMALISED_DATA]
    assert build(DATA_PROFILE, OCC_DS, more).unmatched_skills == [
        "zzz",
        "underwater basket weaving",
    ]


def test_interest_codes_top_two_of_occupation_within_user_top_three():
    # occupation: I 6.98, C 5.39, ...; user: I 6.5, C 5.0, A 3.0 top three
    assert build(DATA_PROFILE, OCC_DS, NORMALISED_DATA).interest_codes == ["I", "C"]
    flipped = dataclasses.replace(
        DATA_PROFILE, riasec={"R": 6.0, "I": 1.0, "A": 1.0, "S": 5.0, "E": 4.0, "C": 3.0}
    )
    # user top three R S E excludes both of the occupation's I and C
    assert build(flipped, OCC_DS, NORMALISED_DATA).interest_codes == []


def test_interest_codes_tie_broken_by_letter_order():
    occ = dataclasses.replace(
        OCC_DS, interests={"R": 4.0, "I": 4.0, "A": 4.0, "S": 1.0, "E": 1.0, "C": 1.0}
    )
    user = dataclasses.replace(
        DATA_PROFILE, riasec={"R": 1.0, "I": 5.0, "A": 5.0, "S": 5.0, "E": 1.0, "C": 1.0}
    )
    # occ top two: R, I ; user top three: I, A, S -> only I
    assert build(user, occ, NORMALISED_DATA).interest_codes == ["I"]


def test_styles_aligned_names_sorted_with_threshold_rules():
    ev = build(DATA_PROFILE, OCC_DS, NORMALISED_DATA)
    expected = sorted(
        ELEMENT_LOOKUP[i][0]
        for i, occ_im in OCC_DS.work_styles.items()
        if i in DATA_PROFILE.work_styles
        and occ_im >= 3.5
        and abs(DATA_PROFILE.work_styles[i] - occ_im) <= 0.75
    )
    assert ev.styles_aligned == expected
    assert ev.styles_aligned == sorted(ev.styles_aligned)


def test_styles_boundaries_inclusive_and_missing_styles_ignored():
    occ = dataclasses.replace(OCC_DS, work_styles={"1.D.1.a": 4.25, "1.D.1.c": 3.4, "1.D.1.d": 4.0})
    prof = dataclasses.replace(
        DATA_PROFILE, work_styles={"1.D.1.a": 3.5, "1.D.1.c": 3.4, "9.9.9": 4.0}
    )
    # 1.D.1.a: gap exactly 0.75 -> in; 1.D.1.c: occ 3.4 < 3.5 -> out; 1.D.1.d: user lacks it
    assert build(prof, occ, NORMALISED_DATA).styles_aligned == ["Innovation"]


def test_evidence_ds_snapshot():
    assert EVIDENCE_DS.job_zone == 4
    assert EVIDENCE_DS.interest_codes == ["I", "C"]
    assert EVIDENCE_DS.styles_aligned == ["Innovation", "Intellectual Curiosity"]
    assert build(DATA_PROFILE, OCC_DS, NORMALISED_DATA).gaps == []
    assert [(m.element_id, m.user_skill) for m in EVIDENCE_DS.transferable][:3] == [
        ("2.C.4.a", "statistics"),
        ("2.A.1.e", "statistics"),
        ("2.A.2.a", "analysis"),
    ]


def fake_courses(durations, *, fell_back=False):
    async def _fake(*, query_key, topic, phrase, db, teachers):
        return CourseFetch(
            [
                Course(
                    title=f"c{i}",
                    url=f"https://x/{query_key}/{i}",
                    provider="youtube",
                    channel="ch",
                    description="d",
                    relevance_score=0.5,
                    rationale="r",
                    duration_minutes=d,
                )
                for i, d in enumerate(durations)
            ],
            fell_back,
        )

    return _fake


async def test_path_minutes_none_when_any_course_lacks_duration(monkeypatch):
    monkeypatch.setattr(evidence, "fetch_many", each(fake_courses([60, None])))
    steps, _ = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert steps[0].minutes is None


async def test_path_minutes_sum_when_every_course_has_duration(monkeypatch):
    monkeypatch.setattr(evidence, "fetch_many", each(fake_courses([60, 45])))
    steps, _ = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert steps and all(s.minutes == 105 for s in steps)


async def test_path_minutes_none_when_no_courses(monkeypatch):
    monkeypatch.setattr(evidence, "fetch_many", each(fake_courses([])))
    steps, _ = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert steps and all(s.courses == [] and s.minutes is None for s in steps)


async def test_path_steps_follow_gap_order_capped_at_five_with_real_query_args(monkeypatch):
    calls = []

    async def _spy(*, query_key, topic, phrase, db, teachers):
        calls.append((query_key, topic, phrase, db, teachers))
        return CourseFetch([], False)

    monkeypatch.setattr(evidence, "fetch_many", each(_spy))
    gaps = [
        Gap(
            element_id=f"2.X.{i}",
            element_name=f"Skill {i}",
            kind="skill",
            importance=5 - i / 10,
            level_required=None,
        )
        for i in range(6)
    ]
    ev = EVIDENCE_DS.model_copy(update={"gaps": gaps})
    marker = object()
    steps, fell_back = await build_learning_path(OCC_DS, ev, db=marker)
    assert fell_back is False
    assert [s.gap.element_id for s in steps] == [g.element_id for g in gaps[:5]]
    phrase = "Skill 0 for adult beginners"  # an element with no phrase of its own
    assert calls[0] == ("element:v3:2.X.0", "Skill 0", phrase, marker, False)
    assert len(calls) == 5


async def test_path_reports_a_fallback_when_any_step_fell_back(monkeypatch):
    calls = 0

    async def _second_falls_back(*, query_key, topic, phrase, db, teachers):
        nonlocal calls
        calls += 1
        return CourseFetch([], calls == 2)

    monkeypatch.setattr(evidence, "fetch_many", each(_second_falls_back))
    steps, fell_back = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert len(steps) == calls and calls >= 2, "every step is still returned"
    assert fell_back is True


async def test_path_reports_no_fallback_when_every_step_was_ranked(monkeypatch):
    monkeypatch.setattr(evidence, "fetch_many", each(fake_courses([60])))
    _, fell_back = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert fell_back is False


def test_profile_without_skills_has_all_important_elements_as_gaps():
    prof = profile_from_normalised({"R": 1, "I": 1, "A": 1, "S": 1, "E": 1, "C": 1}, {}, [])
    ev = build(prof, OCC_DS, [])
    assert ev.transferable == [] and ev.unmatched_skills == []
    # every specialist element rated 3.5 or more, and none of the basic ones
    assert [g.element_id for g in ev.gaps] == ["2.C.4.a", "2.A.1.e", "2.C.3.a", "2.B.3.e"]


async def test_a_link_appears_once_on_a_path_and_the_first_gap_keeps_it(monkeypatch):
    async def _shared(*, query_key, topic, phrase, db, teachers):
        own = f"https://x/{query_key}"
        return CourseFetch(
            [
                Course(
                    title=url,
                    url=url,
                    provider="youtube",
                    channel="ch",
                    description="d",
                    relevance_score=0.5,
                    rationale="r",
                    duration_minutes=30,
                )
                for url in ("https://x/shared", own)
            ],
            False,
        )

    monkeypatch.setattr(evidence, "fetch_many", each(_shared))
    steps, _ = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    urls = [c.url for s in steps for c in s.courses]
    assert len(urls) == len(set(urls)) == len(steps) + 1
    assert steps[0].courses[0].url == "https://x/shared"
    assert [s.minutes for s in steps] == [60] + [30] * (len(steps) - 1)
