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


def test_course_without_length_is_named_alone_and_path_says_no_lengths_known():
    text = _ctx([{"title": "Intro to ML", "duration_minutes": None}])
    assert "Intro to ML" in text and "not given" not in text
    assert "No course lengths are known for this path" in text


def test_path_with_some_lengths_sums_known_minutes_and_counts_missing():
    text = _ctx(
        [
            {"title": "A", "duration_minutes": 45},
            {"title": "B", "duration_minutes": 30},
            {"title": "C", "duration_minutes": None},
        ]
    )
    assert "A (45 min)" in text and "not given" not in text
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


async def test_second_violation_removes_only_the_offending_sentences():
    llm = FakeLLM(["Start with maths. It takes 3-6 months. Then code."])
    out = await guard.enforce("It takes 40 hours.", set(), llm)
    assert out == "Start with maths. Then code."
    assert len(llm.calls) == 1


@pytest.mark.parametrize(
    "sentence",
    [
        "Follow a 12-week plan.",
        "A twelve-week plan works.",
        "An 8-week sprint.",
        "A 12‑week plan.",
        "That is a week of work.",
        "It takes a year.",
        "Give it an hour a day.",
        "About half a year.",
        "Over a year of study.",
        "A month or two should do.",
        "A couple months of effort.",
        "Few weeks at most.",
        "Some weeks of practice.",
        "One and a half hours daily.",
        "Plan on thirteen weeks.",
        "Roughly ninety days.",
        "Watch 1h 30m of video.",
        "Spend 90m on it.",
        "Spend 2h on it.",
    ],
)
def test_guard_catches_compound_article_and_word_forms(sentence):
    assert guard.find_violations(sentence, set()) == [sentence]


def test_guard_allows_a_phrase_that_appears_in_the_context():
    ctx = "Job zone 4: Considerable preparation. Usually 4 years of experience."
    s = "This usually asks for 4 years of experience."
    assert guard.find_violations(s, set()) != []
    assert guard.find_violations(s, set(), ctx) == []


def test_guard_context_match_ignores_spacing_and_dashes():
    assert guard.find_violations("A 4-year degree.", set(), "needs a 4 year degree") == []
    assert guard.find_violations("A 5-year degree.", set(), "needs a 4 year degree") != []


def test_guard_allows_a_user_echo_but_not_other_figures():
    user = "I have 6 months free."
    assert guard.find_violations("With your 6 months free, start.", set(), user) == []
    assert guard.find_violations("Use 7 months.", set(), user) != []


def test_unit_minutes_is_exact():
    assert guard._unit_minutes("Hours") == 60
    assert guard._unit_minutes("wks") == 10080
    with pytest.raises(ValueError):
        guard._unit_minutes("minimum")


async def test_empty_retry_keeps_the_first_reply_and_removes():
    llm = FakeLLM([""])
    out = await guard.enforce("Start. It takes 40 hours.", set(), llm)
    assert out == "Start."


@pytest.mark.parametrize(
    "question",
    [
        "How long would it take?",
        "how much time do I need",
        "How many months is that?",
        "How soon could I do this?",
    ],
)
async def test_the_stock_sentence_is_added_once_at_the_end_when_time_was_asked(question):
    bad = "It takes 3 months. Start with maths. Then give it 2 years."
    out = await guard.enforce(bad, set(), FakeLLM([bad]), question=question)
    assert out == "Start with maths. " + guard.REPLACEMENT


async def test_the_stock_sentence_is_not_repeated_when_the_reply_already_says_so():
    bad = "The data gives no estimate. It takes 3 months."
    out = await guard.enforce(bad, set(), FakeLLM([bad]), question="How long?")
    assert out == "The data gives no estimate."


@pytest.mark.parametrize(
    "question, expected",
    [("What should I do next month?", guard.NOTHING_LEFT), ("How long?", guard.REPLACEMENT)],
)
async def test_a_reply_is_never_empty(question, expected):
    bad = "It takes 3 months."
    out = await guard.enforce(bad, set(), FakeLLM([bad]), question=question)
    assert out == expected and out


async def test_removing_a_step_keeps_the_list_tidy():
    bad = (
        "Do this first.\n\n1. Take the accounting course.\n2. Practise for 3 months.\n"
        "3. Ask your manager. It takes a year.\n\nGood luck."
    )
    out = await guard.enforce(bad, set(), FakeLLM([bad]))
    assert out == (
        "Do this first.\n\n1. Take the accounting course.\n2. Ask your manager.\n\nGood luck."
    )


async def test_the_retry_only_asks_for_the_stock_answer_when_time_was_asked():
    llm = FakeLLM(["Fine."])
    await guard.enforce("It takes 40 hours.", set(), llm, question="What first?")
    assert "gives no estimate" not in llm.calls[0]
    llm = FakeLLM(["Fine."])
    await guard.enforce("It takes 40 hours.", set(), llm, question="How long?")
    assert "gives no estimate" in llm.calls[0]


def test_the_prompt_asks_for_a_direct_answer_with_concrete_steps():
    p = VANTAGE_SYSTEM_PROMPT
    for wanted in (
        "first sentence",
        "1 to 3 concrete next steps",
        "learning path",
        "name a real course",
        "suggestion",
        "Never name a university",
    ):
        assert wanted in p, wanted


# --- service level -------------------------------------------------------------


@pytest.fixture
async def rec(db, work_styles):
    from app.models.profile import Profile
    from app.models.recommendation import Recommendation

    p = Profile(skills=["Python"], riasec={"I": 5}, work_styles={}, education_level="bachelors")
    db.add(p)
    await db.flush()
    r = Recommendation(
        profile_id=p.id,
        result=RESULT
        | {"careers": [_career("15-2051.00", "Data Scientists", "strong", path=None)]},
        model_used="test",
    )
    db.add(r)
    await db.commit()
    return r


def _reply(text):
    return {"choices": [{"message": {"content": text}}]}


async def _send(db, rec, monkeypatch, replies, text="How long?"):
    from app.services.chat import service

    calls = []

    async def fake(**kw):
        calls.append(kw)
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(service.groq, "chat_completion", fake)
    msg = await service.send_message(
        recommendation_id=rec.id, user_text=text, attachment=None, db=db
    )
    return msg, calls


async def test_service_stores_the_retry_text_when_it_is_clean(db, rec, monkeypatch):
    msg, calls = await _send(
        db, rec, monkeypatch, [_reply("It takes 40 hours."), _reply("No estimate in the data.")]
    )
    assert msg.content == "No estimate in the data."
    assert len(calls) == 2 and calls[1]["messages"][-1]["role"] == "system"


async def test_service_replaces_sentences_when_the_retry_still_violates(db, rec, monkeypatch):
    msg, _ = await _send(
        db,
        rec,
        monkeypatch,
        [_reply("Start with maths. It takes 40 hours."), _reply("Maths first. Then 3 months.")],
    )
    assert "hours" not in msg.content and "months" not in msg.content
    assert "The data does not give a time estimate for this." in msg.content


@pytest.mark.parametrize(
    "bad",
    [None, {"choices": []}, {"choices": [{"message": {"content": None}}]}],
)
async def test_service_survives_a_failed_or_malformed_retry(db, rec, monkeypatch, bad):
    from app.llm.client import GroqError

    retry = GroqError(429, "boom") if bad is None else bad
    msg, _ = await _send(db, rec, monkeypatch, [_reply("Start. It takes 40 hours."), retry])
    assert msg.content == "Start. The data does not give a time estimate for this."


async def test_service_survives_an_unexpected_retry_exception(db, rec, monkeypatch):
    msg, _ = await _send(
        db, rec, monkeypatch, [_reply("Start. It takes 40 hours."), RuntimeError("x")]
    )
    assert msg.content == "Start. The data does not give a time estimate for this."


async def test_service_does_not_flag_a_phrase_the_user_wrote(db, rec, monkeypatch):
    msg, calls = await _send(
        db, rec, monkeypatch, [_reply("Fine, with your 6 months free.")], text="I have 6 months."
    )
    assert msg.content == "Fine, with your 6 months free." and len(calls) == 1


@pytest.mark.parametrize(
    "sentence",
    ["Someday soon we will talk.", "Amos said hello.", "Amin wrote it.", "Anyone can try."],
)
def test_vague_quantifier_needs_a_gap_before_the_unit(sentence):
    assert guard.find_violations(sentence, set()) == []


@pytest.mark.parametrize("sentence", ["It is a week.", "Some weeks help.", "A-week-long plan."])
def test_vague_quantifier_positives_still_caught(sentence):
    assert guard.find_violations(sentence, set()) == [sentence]


def test_context_allowance_is_anchored_on_word_boundaries():
    assert guard.find_violations("Plan 2 months.", set(), "I have 12 months.") != []
    assert guard.find_violations("Plan 12 months.", set(), "I have 12 months.") == []
    assert guard.find_violations("Plan 12 months.", set(), "I have 112 months.") != []


def test_guard_keeps_counting_past_a_list_items_second_line():
    text = """1. Take the SQL course.
   It covers joins.
2. Build a small project.
It takes 3 weeks."""
    assert guard._remove(text, set(), "") == (
        "1. Take the SQL course.\n   It covers joins.\n2. Build a small project."
    )


def test_the_prompt_keeps_quiet_about_missing_course_lengths():
    assert "do not remark that a course has no length" in VANTAGE_SYSTEM_PROMPT


def test_prompt_forbids_promising_a_certificate():
    assert "certificate" in VANTAGE_SYSTEM_PROMPT and "badge" in VANTAGE_SYSTEM_PROMPT


def test_prompt_makes_a_path_course_one_of_the_steps():
    assert "at least one step must be a course" in " ".join(VANTAGE_SYSTEM_PROMPT.split())
