"""Vantage's context: the profile, the results with their evidence, and the steering history."""

import pytest

from app.services.chat import service
from app.services.chat.prompts import VANTAGE_SYSTEM_PROMPT, build_context_block

PROFILE = {
    "skills": ["Python", "SQL"],
    "education_level": "bachelors",
    "riasec": {"R": 2.0, "I": 6.5, "A": 3.0, "S": 2.0, "E": 2.5, "C": 5.0},
    "work_styles": {"Innovation": 4, "Empathy": 2},
}


def _evidence(**kw):
    base = {
        "transferable": [
            {
                "user_skill": "Python",
                "element_id": "2.B.3.e",
                "element_name": "Programming",
                "importance": 4.1,
            }
        ],
        "interest_codes": ["I", "C"],
        "styles_aligned": ["Innovation"],
        "gaps": [
            {
                "element_id": "2.C.4.a",
                "element_name": "Mathematics",
                "kind": "knowledge",
                "importance": 4.5,
                "level_required": 4.62,
            }
        ],
        "job_zone": 4,
        "job_zone_label": "Considerable preparation needed",
        "unmatched_skills": [],
    }
    return base | kw


def _career(code, title, tier, *, dismissed=False, path=None, **kw):
    return {
        "code": code,
        "title": title,
        "family": "Computing and maths",
        "tier": tier,
        "fit": 0.8,
        "explanation": f"{title} explanation.",
        "evidence": _evidence(),
        "dismissed": dismissed,
        "path": path,
    } | kw


RESULT = {
    "version": 2,
    "release": "31.0",
    "careers": [
        _career("15-2051.00", "Data Scientists", "strong"),
        _career("15-1252.00", "Software Developers", "stretch"),
        _career("15-9999.00", "Dismissed Analysts", None, dismissed=True),
        _career("11-0000.00", "Never Shown Managers", None),
    ],
    "unmatched_skills": ["underwater basket weaving"],
}
STEERING = [
    {"code": "15-9999.00", "action": "less", "at": "2026-12-06T01:00:00Z"},
    {"code": "15-2051.00", "action": "more", "at": "2026-12-06T01:01:00Z"},
]


def ctx(result=RESULT, steering=STEERING):
    return build_context_block(PROFILE, result, steering)


def test_system_prompt_has_the_grounding_rule_verbatim():
    assert (
        "Only state facts present in the evidence; say when something is not in the data."
        in VANTAGE_SYSTEM_PROMPT
    )


def test_system_prompt_has_no_legacy_roadmap_or_big_five():
    low = VANTAGE_SYSTEM_PROMPT.lower()
    assert "roadmap" not in low and "big five" not in low and "personality" not in low


def test_context_has_profile_skills_riasec_and_work_styles():
    text = ctx()
    assert "Python, SQL" in text
    assert "bachelors" in text
    assert "Investigative" in text and "6.5" in text
    assert "Innovation" in text and "Empathy" in text
    assert "Big Five" not in text and "personality" not in text.lower()


def test_context_has_careers_with_evidence():
    text = ctx()
    assert "Data Scientists" in text and "Software Developers" in text
    assert "Data Scientists explanation." in text
    assert "Python" in text and "Programming" in text  # transferable
    assert "Mathematics" in text and "4.62" in text  # a gap with its required level
    assert "Considerable preparation needed" in text
    assert "strong" in text.lower() and "stretch" in text.lower()


def test_context_marks_dismissed_careers_and_leaves_out_untiered_ones():
    text = ctx()
    assert "Dismissed Analysts" in text
    dismissed_part = text[text.index("Dismissed Analysts") - 300 :]
    assert "dismiss" in dismissed_part.lower()
    assert "Never Shown Managers" not in text


def test_context_has_the_steering_history_in_order_by_title():
    text = ctx()
    assert "Steering" in text
    first = text.index("Dismissed Analysts", text.index("Steering"))
    second = text.index("Data Scientists", text.index("Steering"))
    assert first < second


def test_context_lists_unmatched_skills_and_stored_paths():
    path = [
        {
            "gap": _evidence()["gaps"][0],
            "courses": [{"title": "Maths for data", "duration_minutes": 90}],
            "minutes": 90,
        }
    ]
    result = RESULT | {"careers": [_career("15-2051.00", "Data Scientists", "strong", path=path)]}
    text = ctx(result, [])
    assert "underwater basket weaving" in text
    assert "Maths for data" in text and "90 min" in text
    assert "No steering" in text or "none" in text.lower()


def test_context_without_any_careers_is_still_valid():
    text = ctx({"version": 2, "careers": [], "unmatched_skills": []}, [])
    assert "Python, SQL" in text


def test_no_legacy_helpers_remain():
    assert not hasattr(service, "NEUTRAL_PERSONALITY")


@pytest.mark.parametrize("name", ["_profile_to_dict"])
def test_profile_dict_uses_riasec_and_style_names(name):
    class P:
        skills = ["Python"]
        education_level = "bachelors"
        riasec = {"R": 1.0}
        work_styles = {"1.D.1.a": 4}

    d = getattr(service, name)(P, {"1.D.1.a": "Innovation"})
    assert d["work_styles"] == {"Innovation": 4}
    assert d["riasec"] == {"R": 1.0}
    assert "personality" not in d and "interests" not in d


async def test_an_unknown_career_code_gives_no_routes_context_instead_of_a_500(db_with_fixture):
    from types import SimpleNamespace

    # The code is in the stored result but not in the loaded O*NET data (a snapshot that changed).
    rec = SimpleNamespace(
        result={"careers": [{"code": "00-0000.00", "title": "Gone"}], "reserve_index": []}
    )
    assert await service._routes_context(rec, "00-0000.00", db_with_fixture) is None
