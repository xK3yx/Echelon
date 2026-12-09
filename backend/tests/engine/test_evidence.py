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

OCC_DS = OCC["15-2051.00"]
# The plan's call shape, with the element/work-style name lookup supplied.
build = functools.partial(build_evidence, elements=ELEMENT_LOOKUP)


def test_gaps_are_most_important_missing_elements():
    ev = build(DATA_PROFILE, OCC_DS, NORMALISED_DATA)
    assert [g.importance for g in ev.gaps] == sorted([g.importance for g in ev.gaps], reverse=True)
    assert all(g.element_id not in {m.element_id for m in ev.transferable} for g in ev.gaps)
    assert all(g.importance >= 3.5 for g in ev.gaps)
    assert len(ev.gaps) <= 6


def test_gaps_are_exactly_the_uncovered_important_elements():
    ev = build(DATA_PROFILE, OCC_DS, NORMALISED_DATA)
    expected = sorted(
        (
            (im, i)
            for i, (im, _lv) in OCC_DS.elements.items()
            if im >= 3.5 and i not in DATA_PROFILE.element_ids
        ),
        key=lambda t: (-t[0], t[1]),
    )[:6]
    assert [(g.importance, g.element_id) for g in ev.gaps] == expected
    for g in ev.gaps:
        name, kind = ELEMENT_LOOKUP[g.element_id]
        assert (g.element_name, g.kind) == (name, kind)
        assert g.level_required == OCC_DS.elements[g.element_id][1]


def test_gap_level_required_may_be_null():
    occ = dataclasses.replace(OCC_DS, elements={"2.A.1.f": (4.0, None)})
    ev = build(DATA_PROFILE, occ, NORMALISED_DATA)
    assert [(g.element_id, g.level_required) for g in ev.gaps] == [("2.A.1.f", None)]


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
    assert [(g.element_id, g.importance, g.level_required) for g in EVIDENCE_DS.gaps] == [
        ("2.A.1.d", 3.62, 3.75),
        ("2.A.2.b", 3.62, 4.38),
        ("2.A.1.b", 3.5, 3.75),
    ]
    assert [(m.element_id, m.user_skill) for m in EVIDENCE_DS.transferable][:3] == [
        ("2.C.4.a", "statistics"),
        ("2.A.1.e", "statistics"),
        ("2.A.2.a", "analysis"),
    ]


def fake_courses(durations, *, fell_back=False):
    async def _fake(query_key, career_name, gap_skills, db):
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
    monkeypatch.setattr(evidence, "fetch_courses", fake_courses([60, None]))
    steps, _ = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert steps[0].minutes is None


async def test_path_minutes_sum_when_every_course_has_duration(monkeypatch):
    monkeypatch.setattr(evidence, "fetch_courses", fake_courses([60, 45]))
    steps, _ = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert steps and all(s.minutes == 105 for s in steps)


async def test_path_minutes_none_when_no_courses(monkeypatch):
    monkeypatch.setattr(evidence, "fetch_courses", fake_courses([]))
    steps, _ = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert steps and all(s.courses == [] and s.minutes is None for s in steps)


async def test_path_steps_follow_gap_order_capped_at_five_with_real_query_args(monkeypatch):
    calls = []

    async def _spy(query_key, career_name, gap_skills, db):
        calls.append((query_key, career_name, gap_skills, db))
        return CourseFetch([], False)

    monkeypatch.setattr(evidence, "fetch_courses", _spy)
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
    assert calls[0] == (f"{OCC_DS.code}|2.X.0", OCC_DS.title, ["Skill 0"], marker)
    assert len(calls) == 5


async def test_path_reports_a_fallback_when_any_step_fell_back(monkeypatch):
    calls = 0

    async def _second_falls_back(query_key, career_name, gap_skills, db):
        nonlocal calls
        calls += 1
        return CourseFetch([], calls == 2)

    monkeypatch.setattr(evidence, "fetch_courses", _second_falls_back)
    steps, fell_back = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert len(steps) == calls and calls >= 2, "every step is still returned"
    assert fell_back is True


async def test_path_reports_no_fallback_when_every_step_was_ranked(monkeypatch):
    monkeypatch.setattr(evidence, "fetch_courses", fake_courses([60]))
    _, fell_back = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    assert fell_back is False


def test_profile_without_skills_has_all_important_elements_as_gaps():
    prof = profile_from_normalised({"R": 1, "I": 1, "A": 1, "S": 1, "E": 1, "C": 1}, {}, [])
    ev = build(prof, OCC_DS, [])
    assert ev.transferable == [] and ev.unmatched_skills == []
    assert len(ev.gaps) == 6


async def test_a_link_appears_once_on_a_path_and_the_first_gap_keeps_it(monkeypatch):
    async def _shared(query_key, career_name, gap_skills, db):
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

    monkeypatch.setattr(evidence, "fetch_courses", _shared)
    steps, _ = await build_learning_path(OCC_DS, EVIDENCE_DS, db=None)
    urls = [c.url for s in steps for c in s.courses]
    assert len(urls) == len(set(urls)) == len(steps) + 1
    assert steps[0].courses[0].url == "https://x/shared"
    assert [s.minutes for s in steps] == [60] + [30] * (len(steps) - 1)
