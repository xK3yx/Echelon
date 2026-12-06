"""Vantage must never state a learning time that is not a stored course length."""

import pytest

from app.services.chat import guard
from app.services.chat.prompts import VANTAGE_SYSTEM_PROMPT, build_context_block

from .test_chat_context import PROFILE, RESULT, _career, _evidence


def _path(courses):
    return [{"gap": _evidence()["gaps"][0], "courses": courses, "minutes": None}]


def _ctx(courses):
    result = RESULT | {
        "careers": [_career("15-2051.00", "Data Scientists", "strong", path=_path(courses))]
    }
    return build_context_block(PROFILE, result, [])


def test_course_without_length_is_marked_and_path_says_no_lengths_known():
    text = _ctx([{"title": "Intro to ML", "duration_minutes": None}])
    assert "Intro to ML (length not given)" in text
    assert "No course lengths are known for this path" in text


def test_path_with_some_lengths_sums_known_minutes_and_counts_missing():
    text = _ctx(
        [
            {"title": "A", "duration_minutes": 45},
            {"title": "B", "duration_minutes": 30},
            {"title": "C", "duration_minutes": None},
        ]
    )
    assert "A (45 min)" in text and "C (length not given)" in text
    assert "75 min" in text
    assert "1 course has no length" in text


def test_path_with_all_lengths_gives_the_total():
    text = _ctx([{"title": "A", "duration_minutes": 45}])
    assert "Total known course time: 45 min" in text
    assert "no length" not in text.split("Total known course time")[1]


def test_hard_rules_come_before_the_style_guidance():
    p = VANTAGE_SYSTEM_PROMPT
    assert "Hard rules" in p
    assert p.index("Hard rules") < p.index("How to behave")
    low = p.lower()
    for word in ("hours", "weeks", "months", "years", "salary", "demand"):
        assert word in low
    assert "the data gives no estimate" in low


@pytest.mark.parametrize(
    "sentence",
    [
        "It would range from ≈50 hours to ≈100 hours in total.",
        "Expect roughly 30–40 hours of video.",
        "Most people need 3-6 months.",
        "That takes two weeks.",
        "Maybe 2 yrs of study.",
        "A few months should do.",
        "About 90 mins a day.",
    ],
)
def test_guard_detects_invented_durations(sentence):
    assert guard.find_violations(sentence, set()) == [sentence]


def test_guard_allows_a_stated_course_length():
    assert guard.find_violations("The course is 45 min long.", {45}) == []
    assert guard.find_violations("It runs 1.5 hours.", {90}) == []
    assert guard.find_violations("It runs 45 minutes.", {45}) == []


def test_guard_reads_thousands_separators_as_one_figure():
    assert guard.find_violations("It is 3 611 min.", {3611}) == []
    assert guard.find_violations("It is 3,611 min.", {3611}) == []
    assert guard.find_violations("It is 3,611 min.", {611}) != []


def test_guard_rejects_a_length_that_is_not_stated():
    assert guard.find_violations("The course is 50 min long.", {45}) != []


def test_guard_ignores_plain_text():
    assert guard.find_violations("Mathematics is a gap. Start there.", set()) == []
    assert guard.find_violations("Level 4 of 5, job zone 4.", set()) == []


def test_allowed_minutes_come_from_the_recommendation_paths():
    result = RESULT | {
        "careers": [
            _career(
                "15-2051.00",
                "Data Scientists",
                "strong",
                path=_path(
                    [
                        {"title": "A", "duration_minutes": 45},
                        {"title": "B", "duration_minutes": 30},
                    ]
                ),
            )
        ]
    }
    assert guard.allowed_minutes(result) == {45, 30, 75}


class FakeLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    async def __call__(self, corrective):
        self.calls.append(corrective)
        return self.replies.pop(0)


async def test_clean_reply_is_returned_without_retry():
    llm = FakeLLM([])
    out = await guard.enforce("Fine reply.", set(), llm)
    assert out == "Fine reply." and llm.calls == []


async def test_violation_retries_once_and_uses_the_corrected_reply():
    llm = FakeLLM(["The data gives no estimate."])
    out = await guard.enforce("It takes 40 hours.", set(), llm)
    assert out == "The data gives no estimate."
    assert len(llm.calls) == 1 and "40 hours" in llm.calls[0]


async def test_second_violation_replaces_only_the_offending_sentences():
    llm = FakeLLM(["Start with maths. It takes 3-6 months. Then code."])
    out = await guard.enforce("It takes 40 hours.", set(), llm)
    assert out == ("Start with maths. The data does not give a time estimate for this. Then code.")
    assert len(llm.calls) == 1
