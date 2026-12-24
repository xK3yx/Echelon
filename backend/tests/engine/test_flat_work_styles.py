"""The form starts every work style at 3. Left there, they say nothing about the person."""

import dataclasses

from app.engine.score import work_style_component

from .test_evidence import DATA_PROFILE, NORMALISED_DATA, OCC_DS, build

FLAT = {"1.D.1.a": 3.0, "1.D.1.c": 3.0, "1.D.1.d": 3.0}
DEMANDING = {"1.D.1.a": 4.8, "1.D.1.c": 4.6, "1.D.1.d": 4.5}
UNDEMANDING = {"1.D.1.a": 3.1, "1.D.1.c": 2.9, "1.D.1.d": 3.0}


def test_flat_work_styles_score_every_career_the_same():
    assert work_style_component(FLAT, DEMANDING) == 0.5
    assert work_style_component(FLAT, UNDEMANDING) == 0.5


def test_real_ratings_still_count():
    rated = {**FLAT, "1.D.1.a": 5.0}
    assert work_style_component(rated, DEMANDING) != 0.5


def test_flat_work_styles_are_not_shown_as_aligned():
    flat = dataclasses.replace(DATA_PROFILE, work_styles=dict.fromkeys(OCC_DS.work_styles, 3.0))
    middling = dataclasses.replace(OCC_DS, work_styles=dict.fromkeys(OCC_DS.work_styles, 3.5))
    assert build(flat, middling, NORMALISED_DATA).styles_aligned == []
