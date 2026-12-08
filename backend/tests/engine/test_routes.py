"""Routes in: levels, ladder, apprenticeship, training and the education-gate tie-in."""

from types import SimpleNamespace

import pytest

from app.engine import config as engine_config
from app.engine import routes
from app.engine.evidence import JOB_ZONE_LABELS
from app.engine.pipeline import _routes_reason, run_pipeline
from app.engine.routes import BUCKETS, apprenticeship_years, build_routes, compose_routes
from app.schemas.engine import RoutesReason
from tests.engine.test_pipeline import _row


@pytest.fixture(autouse=True)
def _fresh_cache():
    routes.reset_cache()
    yield
    routes.reset_cache()


def _compose(**kw):
    base = {
        "title": "Test Careers",
        "family": "Computing and maths",
        "education": {},
        "training": {},
        "cips": [],
        "apprenticeships": [],
    }
    return compose_routes(**(base | kw))


def test_bucket_map_covers_all_twelve_categories_as_the_addendum_says():
    assert sorted(BUCKETS) == list(range(1, 13))
    assert BUCKETS[1] == BUCKETS[2] == "Secondary school"
    assert BUCKETS[3] == "Vocational certificate / diploma"
    assert BUCKETS[4] == BUCKETS[5] == "Diploma / associate degree"
    assert BUCKETS[6] == "Bachelor's"
    assert BUCKETS[7] == "Graduate certificate"
    assert BUCKETS[8] == "Master's"
    assert BUCKETS[9] == "Post-master's certificate"
    assert BUCKETS[10] == "Professional degree (e.g. law or medicine; names differ by country)"
    assert BUCKETS[11] == "PhD / doctorate"
    assert BUCKETS[12] == "Postdoctoral research"


async def test_software_developers_ladder_starts_with_foundation_then_bachelors_with_fields(
    db_with_fixture,
):
    r = await build_routes("15-1252.00", db_with_fixture)
    assert r.empty is False
    assert r.levels[0].bucket == "Bachelor's" and r.levels[0].share == pytest.approx(84.8)
    assert len(r.levels) == 1  # no other level reaches 10%
    steps = [s.step for s in r.ladder]
    assert steps[0].startswith("Foundation / pre-university")
    assert r.ladder[0].note and "outside the US" in r.ladder[0].note
    bachelors = next(s for s in r.ladder if s.step == "Bachelor's")
    assert bachelors.fields or bachelors.specialisations
    assert r.source_note == "O*NET, US data"


async def test_electricians_have_an_apprenticeship_without_a_term_and_a_licence_note(
    db_with_fixture,
):
    r = await build_routes("47-2111.00", db_with_fixture)
    assert r.apprenticeship is not None
    assert 1 <= len(r.apprenticeship.titles) <= 3
    assert "Electrician" in r.apprenticeship.titles
    assert r.apprenticeship.years_min is None and r.apprenticeship.years_max is None
    assert r.licence_note is True


async def test_a_career_with_no_education_data_is_empty_but_keeps_other_lines(db_with_fixture):
    r = await build_routes("15-2051.00", db_with_fixture)  # O*NET suppressed Data Scientists' RL
    assert r.empty is True and r.ladder == [] and r.levels == []
    assert r.training.experience  # the training scales are separate data


async def test_unknown_code_raises(db_with_fixture):
    with pytest.raises(routes.UnknownCareer):
        await build_routes("00-0000.00", db_with_fixture)


def test_apprenticeship_years_are_hours_over_2000_rounded_to_half_years():
    assert apprenticeship_years([8000, 10000, None]) == (4.0, 5.0)
    assert apprenticeship_years([7300]) == (3.5, 3.5)
    assert apprenticeship_years([6900, 9100]) == (3.5, 4.5)
    assert apprenticeship_years([None, None]) == (None, None)
    assert apprenticeship_years([]) == (None, None)


def test_apprenticeship_with_hours_reports_a_range():
    r = _compose(
        family="Trades, services and technical",
        apprenticeships=[("Electrician", 8000), ("Wireman", 10000)],
    )
    assert (r.apprenticeship.years_min, r.apprenticeship.years_max) == (4.0, 5.0)
    assert r.licence_note is True


def test_licence_note_needs_both_an_apprenticeship_and_the_trades_family():
    app = [("Electrician", None)]
    assert _compose(family="Computing and maths", apprenticeships=app).licence_note is False
    assert _compose(family="Trades, services and technical").licence_note is False


def test_headline_is_the_top_two_buckets_at_least_ten_percent():
    r = _compose(education={6: 55.0, 8: 25.0, 11: 12.0, 5: 8.0})
    assert [(lv.bucket, lv.share) for lv in r.levels] == [("Bachelor's", 55.0), ("Master's", 25.0)]


def test_categories_in_one_bucket_are_added_together():
    r = _compose(education={1: 6.0, 2: 14.0, 6: 70.0, 5: 10.0})
    shares = {lv.bucket: lv.share for lv in r.levels}
    assert shares == {"Bachelor's": 70.0, "Secondary school": 20.0}


def test_ladder_is_in_level_order_from_buckets_with_ten_percent_or_more():
    r = _compose(education={6: 50.0, 8: 30.0, 11: 12.0, 12: 8.0})
    assert [s.step for s in r.ladder][1:] == ["Bachelor's", "Master's", "PhD / doctorate"]


def test_no_foundation_step_without_a_bachelors_level():
    r = _compose(education={3: 70.0, 2: 30.0})
    assert [s.step for s in r.ladder] == ["Secondary school", "Vocational certificate / diploma"]


def test_fields_are_the_first_six_cip_titles_by_code_and_the_rest_are_more():
    cips = [(f"11.01{i:02d}", f"Programme {i}") for i in range(1, 9)][::-1]
    r = _compose(education={6: 100.0}, cips=cips)
    step = next(s for s in r.ladder if s.step == "Bachelor's")
    assert step.fields == [f"Programme {i}" for i in range(1, 7)]
    assert step.more_fields == ["Programme 7", "Programme 8"]
    assert step.specialisations is None


def test_programmes_spanning_several_four_digit_series_become_specialisations():
    cips = [
        ("11.0101", "Computer Science"),
        ("11.0102", "Artificial Intelligence"),
        ("27.0501", "Statistics, General"),
    ]
    r = _compose(education={6: 60.0, 8: 40.0}, cips=cips)
    step = next(s for s in r.ladder if s.step == "Bachelor's")
    assert step.fields is None
    assert [(g.series_title, g.programs) for g in step.specialisations] == [
        ("Computer Science", ["Computer Science", "Artificial Intelligence"]),
        ("Statistics, General", ["Statistics, General"]),
    ]
    masters = next(s for s in r.ladder if s.step == "Master's")
    assert masters.specialisations == step.specialisations  # reused


def test_phd_step_adds_research_experience_when_work_experience_is_over_four_years():
    edu = {6: 40.0, 11: 60.0}
    long_rw = _compose(education=edu, training={"RW": {8: 70.0, 7: 30.0}})
    short_rw = _compose(education=edu, training={"RW": {7: 70.0, 6: 30.0}})
    assert next(s for s in long_rw.ladder if s.step == "PhD / doctorate").note == (
        "Research experience"
    )
    assert next(s for s in short_rw.ladder if s.step == "PhD / doctorate").note is None


def test_phd_step_adds_research_experience_for_engineering_and_science():
    r = _compose(education={6: 40.0, 11: 60.0}, family="Engineering and science")
    assert next(s for s in r.ladder if s.step == "PhD / doctorate").note == "Research experience"


def test_training_lines_use_the_modal_category_in_plain_words_without_new_durations():
    r = _compose(
        education={6: 100.0},
        training={"OJ": {6: 50.0, 3: 30.0}, "PT": {1: 60.0, 3: 40.0}, "RW": {7: 55.0, 8: 45.0}},
    )
    assert r.training.on_the_job == "On the job: usually over 1 year, up to 2 years"
    assert r.training.on_site == "On-site training: usually none"
    assert r.training.experience == "Experience: usually 2–4 years in related work"


def test_no_training_rows_gives_no_lines():
    r = _compose(education={6: 100.0})
    assert (r.training.on_the_job, r.training.on_site, r.training.experience) == (None,) * 3


def test_on_site_training_uses_its_own_wording_not_the_on_the_job_wording():
    r = _compose(
        education={6: 100.0},
        training={"PT": {2: 100.0}, "OJ": {2: 100.0}},
    )
    assert r.training.on_site == "On-site training: usually up to 1 month"
    assert r.training.on_the_job == (
        "On the job: usually beyond a short demonstration, up to 1 month"
    )
    assert routes.PT_WORDS[1] == "none"


def test_distribution_lists_every_bucket_including_those_under_ten_percent():
    r = _compose(education={6: 60.0, 8: 30.0, 11: 6.0, 12: 4.0})
    assert [lv.bucket for lv in r.levels] == ["Bachelor's", "Master's"]
    assert [(lv.bucket, lv.share) for lv in r.distribution] == [
        ("Bachelor's", 60.0),
        ("Master's", 30.0),
        ("PhD / doctorate", 6.0),
        ("Postdoctoral research", 4.0),
    ]
    assert _compose().distribution == []


def test_every_training_category_has_a_plain_wording():
    assert sorted(routes.RW_WORDS) == list(range(1, 12))
    assert sorted(routes.PT_WORDS) == list(range(1, 10))
    assert sorted(routes.OJ_WORDS) == list(range(1, 10))


def test_the_routes_context_text_carries_the_headline_and_evidence():
    r = _compose(
        education={6: 70.0, 8: 30.0},
        cips=[("11.0101", "Computer Science")],
        apprenticeships=[("Electrician", 8000), ("Wireman", 10000)],
        family="Trades, services and technical",
        training={"RW": {7: 100.0}},
    )
    text = routes.format_for_context(r, "Test Careers")
    assert "Bachelor's (70%) · Master's (30%)" in text
    assert "about 4–5 years in US programmes" in text
    assert "Test Careers" in text
    assert "Bachelor's (70%)" in text and "Master's (30%)" in text
    assert "Computer Science" in text and "Electrician" in text
    assert "2–4 years" in text
    assert routes.LICENCE_NOTE in text


def test_empty_routes_context_says_so():
    assert routes.NO_EDUCATION_DATA in routes.format_for_context(_compose(), "Test Careers")


def test_empty_routes_with_cip_links_still_carry_fields_of_study_and_no_ladder():
    cips = [(f"11.01{i:02d}", f"Programme {i}") for i in range(1, 9)][::-1]
    r = _compose(cips=cips)
    assert r.empty is True and r.ladder == [] and r.levels == []
    assert r.fields == [f"Programme {i}" for i in range(1, 7)]
    assert r.more_fields == ["Programme 7", "Programme 8"]
    assert r.specialisations is None


def test_empty_routes_with_cips_across_series_use_specialisations():
    cips = [("11.0101", "Computer Science"), ("27.0501", "Statistics, General")]
    r = _compose(cips=cips)
    assert r.fields is None
    assert [(g.series_title, g.programs) for g in r.specialisations] == [
        ("Computer Science", ["Computer Science"]),
        ("Statistics, General", ["Statistics, General"]),
    ]


def test_empty_routes_without_cip_links_have_no_fields():
    r = _compose()
    assert r.fields is None and r.specialisations is None and r.more_fields == []


def test_routes_with_education_data_keep_fields_on_the_ladder_only():
    r = _compose(education={6: 100.0}, cips=[("11.0101", "Computer Science")])
    assert r.fields is None and r.specialisations is None and r.more_fields == []


def test_empty_routes_context_lists_the_fields_of_study():
    r = _compose(cips=[("11.0101", "Computer Science"), ("11.0102", "Artificial Intelligence")])
    text = routes.format_for_context(r, "Test Careers")
    assert routes.NO_EDUCATION_DATA in text
    assert "fields: Computer Science; Artificial Intelligence" in text
    assert "Bachelor" not in text


async def test_data_scientists_empty_routes_carry_their_cip_fields(db_with_fixture):
    r = await build_routes("15-2051.00", db_with_fixture)
    assert r.empty is True
    assert r.fields or r.specialisations


async def test_a_career_the_education_gate_demoted_opens_its_routes(db_with_fixture):
    diploma = await run_pipeline(
        SimpleNamespace(**_row(education_level="diploma")), db_with_fixture, None, []
    )
    zone_max = engine_config.EDUCATION_MAX_ZONE["diploma"]
    strong_rules = engine_config.STRONG

    def passes_all_but_the_gate(c) -> bool:
        return (
            c.components.skills >= strong_rules["skills_min"]
            and c.components.interest >= strong_rules["interest_min"]
            and c.evidence.job_zone > zone_max
        )

    expected = {c.code for c in diploma.careers if passes_all_but_the_gate(c)}
    assert expected, "the fixture needs a zone-5 career that would be strong without the gate"
    assert all(c.tier != "strong" for c in diploma.careers if c.code in expected)
    for card in diploma.careers:
        assert card.routes_open is (card.code in expected)
        if card.code not in expected:
            assert card.routes_reason is None
            continue
        assert card.routes_reason.your_level == "a diploma"
        dist = (await build_routes(card.code, db_with_fixture)).distribution
        want = routes.needed_phrase(dist, "diploma", card.evidence.job_zone)
        assert card.routes_reason.needed_bucket == want
        assert want != "a vocational certificate or diploma"


async def test_with_no_education_data_the_reason_names_the_job_zones_education(db_with_fixture):
    # Bioinformatics Scientists (zone 5) has no RL data in the fixture: the reason falls back to
    # the job zone, worded as O*NET's Job Zone education ("most require graduate school").
    assert (await build_routes("19-1029.01", db_with_fixture)).levels == []
    reason = await _routes_reason(db_with_fixture, "19-1029.01", 5, "diploma")
    assert reason.needed_bucket == "a graduate degree"
    assert routes.reason_line(reason) == (
        "This usually needs a graduate degree; you've told us a diploma."
    )


async def test_with_rl_data_the_reason_is_the_buckets_phrase_not_its_label(db_with_fixture):
    # Software Developers: 85% Bachelor's in O*NET's data.
    reason = await _routes_reason(db_with_fixture, "15-1252.00", 4, "diploma")
    assert reason.needed_bucket == "a bachelor's degree"
    line = routes.reason_line(reason)
    assert line == "This usually needs a bachelor's degree; you've told us a diploma."


def test_the_sentence_for_a_rl_bucket_reads_correctly():
    line = routes.reason_line(
        RoutesReason(needed_bucket=routes.BUCKET_PHRASES[BUCKETS[12]], your_level="a diploma")
    )
    assert line == "This usually needs postdoctoral research; you've told us a diploma."
    line = routes.reason_line(
        RoutesReason(needed_bucket=routes.BUCKET_PHRASES[BUCKETS[1]], your_level="high school")
    )
    assert line == "This usually needs a secondary school diploma; you've told us high school."


def test_every_rl_bucket_has_a_phrase_with_its_own_article():
    assert set(routes.BUCKET_PHRASES) == set(routes.BUCKET_ORDER)
    assert list(routes.BUCKET_PHRASES.values()) == [
        "a secondary school diploma",
        "a vocational certificate or diploma",
        "an associate degree",
        "a bachelor's degree",
        "a graduate certificate",
        "a master's degree",
        "a post-master's certificate",
        "a professional degree",
        "a PhD or doctorate",
        "postdoctoral research",
    ]


@pytest.mark.parametrize("zone", [1, 2, 3, 4, 5])
def test_every_job_zone_fallback_reads_as_a_sentence(zone):
    phrase = routes.JOB_ZONE_EDUCATION[zone]
    line = routes.reason_line(RoutesReason(needed_bucket=phrase, your_level="high school"))
    assert line == f"This usually needs {phrase}; you've told us high school."
    # The phrase carries its own article, and is not the job-zone title.
    assert phrase.startswith("a ") and phrase[2] not in "aeiou"
    assert "preparation" not in line and phrase != JOB_ZONE_LABELS[zone]


async def test_old_stored_results_without_the_gate_fields_still_validate(db_with_fixture):
    from app.schemas.engine import ResultsV2

    run = await run_pipeline(SimpleNamespace(**_row()), db_with_fixture, None, [])
    data = run.model_dump()
    for c in data["careers"]:
        c.pop("routes_open")
        c.pop("routes_reason")
    old = ResultsV2.model_validate(data)
    assert all(c.routes_open is False and c.routes_reason is None for c in old.careers)


def _titles(*names):
    return _compose(apprenticeships=[(n, None) for n in names]).apprenticeship.titles


def test_apprenticeship_titles_drop_military_codes_with_a_digit_in_parentheses():
    assert _titles("Services (Base Facilities), (3m0x1)", "Public Affairs") == ["Public Affairs"]


def test_apprenticeship_titles_strip_the_nof_marker_case_insensitively():
    assert _titles("Community Health Worker (Nof)", "Physical Therapist Assistant (NOF)") == [
        "Community Health Worker",
        "Physical Therapist Assistant",
    ]
    assert _titles("Wellness (nof) Coach") == ["Wellness Coach"]


def test_apprenticeship_titles_dedupe_after_stripping_and_for_reversed_comma_variants():
    assert _titles("Community Health Worker", "Community Health Worker (Nof)") == [
        "Community Health Worker"
    ]
    assert _titles("Chief, Cook", "Cook, Chief") == ["Chief, Cook"]
    assert _titles("electrician", "Electrician") == ["Electrician"]


def test_apprenticeship_titles_drop_mil_only_titles_with_or_without_a_space():
    assert _titles(
        "Systems Planning and Implementation(Mil Only)",
        "Systems Planning (MIL ONLY)",
        "Systems Analyst",
    ) == ["Systems Analyst"]


def test_a_long_parenthetical_with_a_digit_is_not_a_military_code():
    assert _titles("Machine Setter (Existing Title: Machine Operator 1)") == [
        "Machine Setter (Existing Title: Machine Operator 1)"
    ]
    assert _titles("Services (3m0x1)", "Baker") == ["Baker"]


def test_cleaned_out_titles_let_the_next_ones_in():
    r = _titles("A (1x2)", "B (2y3)", "C (3z4)", "Cook, Chief", "Chief, Cook", "Baker", "Mason")
    assert len(r) == 3 and "Baker" in r and "Mason" in r


def test_an_apprenticeship_with_no_surviving_titles_is_kept_with_an_empty_list():
    r = _compose(
        family="Trades, services and technical",
        apprenticeships=[("Services (Base Facilities), (3m0x1)", 8000)],
    )
    assert r.apprenticeship is not None and r.apprenticeship.titles == []
    assert r.licence_note is True
    with_years = routes.format_for_context(r, "Test Careers")
    assert (
        "Apprenticeship: paid training while working (about 4 years in US programmes)" in with_years
    )
    bare = _compose(apprenticeships=[("Services (Base Facilities), (3m0x1)", None)])
    lines = routes.format_for_context(bare, "Test Careers").splitlines()
    assert "Apprenticeship: paid training while working" in lines
    assert not any(line.rstrip().endswith((":", ";")) for line in lines)


def _dist(education: dict[int, float]):
    return _compose(education=education).distribution


def test_the_needed_level_ranks_above_the_persons_own_level():
    # Natural Sciences Managers: zone 5, but Bachelor's is the most common level. A bachelor's
    # profile must not be told "needs a bachelor's degree; you've told us a bachelor's degree".
    dist = _dist({6: 48.0, 8: 22.0, 11: 20.0, 4: 10.0})
    phrase = routes.needed_phrase(dist, "bachelors", 5)
    assert phrase == "a master's degree"
    assert routes.reason_line(
        RoutesReason(needed_bucket=phrase, your_level="a bachelor's degree")
    ) == ("This usually needs a master's degree; you've told us a bachelor's degree.")


def test_the_normal_case_is_the_most_common_level_when_it_is_above_the_persons():
    dist = _dist({6: 85.0, 8: 10.0, 4: 5.0})
    assert routes.needed_phrase(dist, "diploma", 4) == "a bachelor's degree"
    assert routes.needed_phrase(dist, "high_school", 4) == "a bachelor's degree"
    # With no education told, nothing is ranked out.
    assert routes.needed_phrase(dist, None, 4) == "a bachelor's degree"


def test_a_level_under_ten_percent_is_only_used_when_none_above_qualifies():
    # Above a bachelor's profile: Master's is 6%, which is under 10%, but it is all there is.
    dist = _dist({6: 90.0, 8: 6.0, 4: 4.0})
    assert routes.needed_phrase(dist, "bachelors", 5) == "a master's degree"
    # A 10%+ level above the person's wins over a bigger share that is below 10%.
    dist = _dist({3: 50.0, 6: 40.0, 8: 6.0, 11: 4.0})
    assert routes.needed_phrase(dist, "diploma", 5) == "a bachelor's degree"


def test_with_no_level_above_the_persons_the_job_zone_names_the_education():
    dist = _dist({1: 60.0, 3: 40.0})
    assert routes.needed_phrase(dist, "diploma", 5) == "a graduate degree"
    assert routes.needed_phrase([], "high_school", 4) == "a bachelor's degree"


@pytest.mark.parametrize("level", ["high_school", "diploma", "bachelors", "masters", "phd"])
@pytest.mark.parametrize(
    "education",
    [{6: 100.0}, {1: 70.0, 6: 30.0}, {3: 60.0, 4: 40.0}, {11: 100.0}, {8: 55.0, 6: 45.0}],
)
def test_the_needed_phrase_never_names_the_persons_own_level(level, education):
    phrase = routes.needed_phrase(_dist(education), level, 5)
    own = {
        "high_school": {"a secondary school diploma"},
        "diploma": {"a vocational certificate or diploma", "an associate degree"},
        "bachelors": {"a bachelor's degree"},
        "masters": {"a master's degree"},
        "phd": {"a PhD or doctorate"},
    }[level]
    assert phrase not in own


async def test_routes_reason_uses_the_level_above_the_persons_not_the_most_common(
    db_with_fixture, monkeypatch
):
    async def fake(code, db):
        return _compose(education={6: 48.0, 8: 22.0, 11: 20.0, 4: 10.0})

    monkeypatch.setattr("app.engine.pipeline.build_routes", fake)
    reason = await _routes_reason(db_with_fixture, "11-9121.00", 5, "bachelors")
    assert reason.needed_bucket == "a master's degree"
    assert reason.your_level == "a bachelor's degree"
