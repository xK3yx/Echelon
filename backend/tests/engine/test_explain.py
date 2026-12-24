import json

import pytest

from app.engine.explain import (
    _fill_copied_fields,
    explain_all,
    template_explanation,
    user_skill_count,
    validate_explanation,
)
from app.llm.client import GroqError
from app.llm.prompts import EXPLANATION_SYSTEM_PROMPT
from app.schemas.engine import Evidence, SkillMatch
from tests.engine.conftest import EVIDENCE_DS, TITLES

OCC = "Data Scientists"
EMPTY = Evidence(
    transferable=[],
    interest_codes=[],
    styles_aligned=[],
    gaps=[],
    job_zone=4,
    job_zone_label="Considerable preparation",
    unmatched_skills=[],
)


class FakeLlm:
    """Returns each scripted answer in turn (the last repeats); an Exception is raised."""

    def __init__(self, *answers, always=None):
        self.answers = [always] if always is not None else list(answers)
        self.calls = []

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False):
        self.calls.append(
            {
                "messages": messages,
                "max_tokens": max_tokens,
                "t": temperature,
                "json_mode": json_mode,
            }
        )
        a = self.answers[min(len(self.calls), len(self.answers)) - 1]
        if isinstance(a, Exception):
            raise a
        return a


def problems(text, evidence=EVIDENCE_DS):
    return validate_explanation(text, evidence, OCC, TITLES)


def _ev(**kw):
    base = EVIDENCE_DS.model_dump()
    base.update(kw)
    return Evidence(**base)


def test_rejects_invented_number():
    assert problems("You need 3 months.")


def test_rejects_other_career_title():
    assert problems("Also consider Statisticians.")


def test_accepts_grounded_text():
    txt = f"{len(EVIDENCE_DS.transferable)} of your skills carry over, including Programming."
    assert problems(txt) == []


def test_rejects_spelled_out_number_unless_allowed():
    assert problems("Three months of study would help.")
    assert problems("It takes about nine months.")
    one = _ev(transferable=EVIDENCE_DS.transferable[:1])
    assert problems("One of your skills carries over.", one) == []


def test_percent_and_decimals():
    assert problems("It is a 50% match.")
    imp = EVIDENCE_DS.transferable[0].importance
    assert problems(f"Programming has importance {round(imp, 1)}.") == []
    assert problems("Programming has importance 9.9.")


def test_gap_count_allowed_but_job_zone_wording_is_not():
    assert problems(f"There are {len(EVIDENCE_DS.gaps)} gaps.") == []
    assert problems(f"It is job zone {EVIDENCE_DS.job_zone}.")


def test_rejects_element_name_not_in_evidence():
    allowed = {t.element_name for t in EVIDENCE_DS.transferable} | {
        g.element_name for g in EVIDENCE_DS.gaps
    }
    assert "Negotiation" not in allowed
    assert problems("Negotiation will matter here.")


def test_allows_gap_and_transferable_names():
    t = EVIDENCE_DS.transferable[0].element_name
    g = EVIDENCE_DS.gaps[0].element_name
    assert problems(f"{t} carries over. {g} is the gap.") == []


def test_element_names_override_and_shared_names():
    ev = _ev(
        transferable=[
            SkillMatch(user_skill="x", element_id="a", element_name="Mathematics", importance=4.0)
        ],
        gaps=[],
    )
    names = ["Mathematics", "Writing"]
    assert validate_explanation("Mathematics helps.", ev, OCC, TITLES, element_names=names) == []
    assert validate_explanation("Writing helps.", ev, OCC, TITLES, element_names=names)
    assert validate_explanation("mathematics helps", ev, OCC, TITLES, element_names=names) == []


def test_interest_names_follow_interest_codes():
    ev = _ev(interest_codes=["I", "C"])
    assert problems("It fits your Investigative interest.", ev) == []
    assert problems("It fits your Artistic interest.", ev)


def test_title_inside_occ_title_is_ignored():
    titles = {"Data Scientists", "Scientists"}
    assert validate_explanation("Data Scientists fit you.", EVIDENCE_DS, OCC, titles) == []
    assert validate_explanation("Scientists also fit.", EVIDENCE_DS, OCC, titles)


def test_rejects_over_60_words():
    assert problems(" ".join(["fine"] * 61))
    assert problems(" ".join(["fine"] * 60)) == []


def test_template_passes_validator():
    assert problems(template_explanation(EVIDENCE_DS, OCC)) == []
    assert problems(template_explanation(EMPTY, OCC), EMPTY) == []


def test_template_clauses_omitted_gracefully():
    assert (
        template_explanation(EMPTY, OCC)
        == "Data Scientists is in your results based on your profile."
    )
    only_gap = _ev(transferable=[], interest_codes=[], styles_aligned=[])
    text = template_explanation(only_gap, OCC)
    assert text.startswith("The main gap is") and ".." not in text
    interest_first = _ev(transferable=[], interest_codes=["I"])
    assert template_explanation(interest_first, OCC).startswith("It matches your Investigative")
    one = _ev(transferable=EVIDENCE_DS.transferable[:1])
    assert template_explanation(one, OCC).startswith("One of your skills carries over")
    assert problems(template_explanation(one, OCC), one) == []


CODE, OTHER = "15-2051.00", "15-2041.00"
GOOD = "Programming carries over for you."
BAD = "It takes 9 months."
JOBS = {CODE: (EVIDENCE_DS, OCC), OTHER: (EVIDENCE_DS, "Statisticians")}


def reply(**texts):
    return json.dumps({{"a": CODE, "b": OTHER}[k]: v for k, v in texts.items()})


def sent_careers(call) -> dict:
    return json.loads(call["messages"][-1]["content"].split("\n", 2)[1])


async def test_every_career_is_worded_in_one_request():
    llm = FakeLlm(reply(a=f"  {GOOD}\n", b=GOOD))
    assert await explain_all(JOBS, TITLES, llm) == {CODE: (GOOD, "llm"), OTHER: (GOOD, "llm")}
    assert len(llm.calls) == 1
    assert llm.calls[0]["json_mode"] and llm.calls[0]["t"] == 0.2
    sent = sent_careers(llm.calls[0])
    assert [sent[CODE]["career"], sent[OTHER]["career"]] == [OCC, "Statisticians"]


async def test_only_the_failed_careers_are_sent_back_once():
    llm = FakeLlm(reply(a=GOOD, b=BAD), reply(b=GOOD))
    assert await explain_all(JOBS, TITLES, llm) == {CODE: (GOOD, "llm"), OTHER: (GOOD, "llm")}
    assert len(llm.calls) == 2
    assert list(sent_careers(llm.calls[1])) == [OTHER]
    assert "number not in the evidence: 9" in llm.calls[1]["messages"][-1]["content"]


async def test_what_still_fails_gets_its_template():
    llm = FakeLlm(reply(a=GOOD, b=BAD))
    out = await explain_all(JOBS, TITLES, llm)
    assert out[CODE] == (GOOD, "llm")
    assert out[OTHER] == (template_explanation(EVIDENCE_DS, "Statisticians"), "template")
    assert len(llm.calls) == 2


@pytest.mark.parametrize("answer", ["not json", "[1, 2]", "{}", '{"15-2051.00": 3}'])
async def test_an_unusable_reply_is_asked_for_once_more(answer):
    llm = FakeLlm(answer, reply(a=GOOD, b=GOOD))
    out = await explain_all(JOBS, TITLES, llm)
    assert {source for _, source in out.values()} == {"llm"} and len(llm.calls) == 2


@pytest.mark.parametrize("exc", [GroqError(429, "rate limited"), TimeoutError(), RuntimeError("x")])
async def test_llm_exception_falls_back_at_once_without_a_retry(exc):
    llm = FakeLlm(exc)
    out = await explain_all(JOBS, TITLES, llm)
    assert out[CODE] == (template_explanation(EVIDENCE_DS, OCC), "template")
    assert {source for _, source in out.values()} == {"template"} and len(llm.calls) == 1


async def test_a_failing_retry_keeps_what_already_passed():
    llm = FakeLlm(reply(a=GOOD, b=BAD), GroqError(429, "rate limited"))
    out = await explain_all(JOBS, TITLES, llm)
    assert out[CODE] == (GOOD, "llm") and out[OTHER][1] == "template"


async def test_no_llm_uses_templates_and_no_careers_means_no_request():
    out = await explain_all(JOBS, TITLES, None)
    assert out[CODE] == (template_explanation(EVIDENCE_DS, OCC), "template")
    llm = FakeLlm("{}")
    assert await explain_all({}, TITLES, llm) == {} and llm.calls == []


async def test_only_what_the_wording_needs_is_sent():
    ev = _ev(
        transferable=[
            _match(f"skill {i}", e, n, i)
            for i, e, n in [
                (1.0, "a", "Writing"),
                (5.0, "b", "Programming"),
                (4.0, "c", "Mathematics"),
                (3.0, "d", "Speaking"),
                (2.0, "e", "Science"),
            ]
        ],
        gaps=[
            g.model_copy(update={"element_name": f"gap {i}"})
            for i, g in enumerate((EVIDENCE_DS.gaps * 3)[:3])
        ],
        interest_codes=["I"],
        unmatched_skills=["underwater basket weaving"],
    )
    llm = FakeLlm("{}")
    await explain_all({CODE: (ev, OCC)}, TITLES, llm)
    sent = sent_careers(llm.calls[0])[CODE]
    assert set(sent) == {
        "career",
        "transferable",
        "user_skill_count",
        "gaps",
        "interests",
        "styles_aligned",
        "job_zone_label",
    }
    assert [t["covers"] for t in sent["transferable"]] == [
        "Programming",
        "Mathematics",
        "Speaking",
        "Science",
    ]
    assert len(sent["gaps"]) == 2 and sent["user_skill_count"] == 5
    assert sent["interests"] == ["Investigative"]
    system = llm.calls[0]["messages"][0]["content"]
    assert "job_zone_label" in system and "user_skill_count" in system
    assert "RIASEC letter" in system and 'never write "job zone"' in system.lower()
    assert "count of gaps" not in system


async def test_twelve_careers_stay_within_the_token_budget():
    jobs = {f"11-10{i:02}.00": (EVIDENCE_DS, OCC) for i in range(12)}
    llm = FakeLlm("{}")
    await explain_all(jobs, TITLES, llm)
    call = llm.calls[0]
    # about four characters a token, plus the client's reasoning headroom
    used = len(json.dumps(call["messages"])) / 4 + call["max_tokens"] + 1024
    assert used < 6000 and call["max_tokens"] >= 12 * 90


@pytest.mark.parametrize(
    "text",
    [
        "It takes a year.",
        "Several months of study would help.",
        "Thirty minutes a day is enough.",
        "A few weeks of practice.",
        "Plan for 5 hours.",
        "Most of it is a percent of effort.",
        "About 50 per cent of roles.",
        "Match is high (%).",
        "Years of practice help.",
    ],
)
def test_rejects_any_time_word_or_percent(text):
    assert any("time or percentage" in p for p in problems(text))


def test_time_word_check_does_not_flag_substrings():
    # "today", "daytime" and "monthly" are not time units; "weekend" is not either.
    assert not any("time or percentage" in p for p in problems("Programming matters today."))


def test_template_has_no_time_words_even_when_sparse():
    assert problems(template_explanation(EVIDENCE_DS, OCC)) == []


# ---- wording: user skills, not elements; plain words for preparation and interests


def _match(user_skill, element_id, name, importance=4.0):
    return SkillMatch(
        user_skill=user_skill, element_id=element_id, element_name=name, importance=importance
    )


def test_template_counts_distinct_user_skills_not_elements():
    one_skill_four_elements = _ev(
        transferable=[
            _match("Python", "2.B.3.e", "Programming", 4.5),
            _match("Python", "2.C.3.a", "Computers and Electronics", 4.2),
            _match("Python", "2.A.1.e", "Mathematics", 4.0),
            _match("Python", "2.A.2.a", "Critical Thinking", 3.9),
        ]
    )
    text = template_explanation(one_skill_four_elements, OCC)
    assert text.startswith("One of your skills carries over")
    assert "4 of your skills" not in text
    two_skills = _ev(
        transferable=[
            _match("Python", "2.B.3.e", "Programming", 4.5),
            _match("Python", "2.C.3.a", "Computers and Electronics", 4.2),
            _match("statistics", "2.A.1.e", "Mathematics", 4.0),
        ]
    )
    text = template_explanation(two_skills, OCC)
    assert text.startswith("2 of your skills carry over") and "3 of your" not in text
    assert problems(text, two_skills) == []
    assert (
        problems(template_explanation(one_skill_four_elements, OCC), one_skill_four_elements) == []
    )


@pytest.mark.parametrize(
    "text",
    [
        "This sits in job zone 4.",
        "It is a Job Zone 4 career.",
        "It suits your Investigative (I) interest.",
        "It suits your interests (C).",
    ],
)
def test_rejects_job_zone_wording_and_riasec_letters(text):
    ev = _ev(interest_codes=["I", "C"])
    assert problems(text, ev)


def test_plain_preparation_and_interest_wording_passes():
    ev = _ev(interest_codes=["I"])
    assert (
        problems("It needs considerable preparation and matches your Investigative interest.", ev)
        == []
    )


def test_the_user_skill_count_is_an_allowed_number():
    ev = _ev(
        transferable=[
            _match("Python", "2.B.3.e", "Programming", 4.5),
            _match("Python", "2.C.3.a", "Computers and Electronics", 4.2),
            _match("statistics", "2.A.1.e", "Mathematics", 4.0),
        ],
        gaps=[],
        job_zone=4,
    )
    assert problems("2 of your skills carry over.", ev) == []


@pytest.mark.parametrize(
    "text",
    [
        "The user has skills that carry over.",
        "This matches the user's interests.",
        "A good fit for this user.",
        "A user’s skills carry over.",
    ],
)
def test_validator_rejects_third_person_address(text):
    problems = validate_explanation(text, EVIDENCE_DS, "Data Scientists", TITLES)
    assert any("you" in p for p in problems)


def test_prompt_asks_for_second_person():
    from app.llm.prompts import EXPLANATION_SYSTEM_PROMPT

    assert '"you"' in EXPLANATION_SYSTEM_PROMPT
    assert "the user" not in EXPLANATION_SYSTEM_PROMPT


def test_prompt_says_preparation_belongs_to_the_career():
    from app.llm.prompts import EXPLANATION_SYSTEM_PROMPT

    assert "what the career requires, not what the reader has" in EXPLANATION_SYSTEM_PROMPT


async def test_a_field_name_the_model_copied_is_replaced_by_its_value():
    text = "You have user_skill_count transferable skills. It is job_zone_label."
    out = await explain_all(JOBS, TITLES, FakeLlm(reply(a=text, b=GOOD)))
    assert out[CODE] == (
        f"You have {user_skill_count(EVIDENCE_DS)} transferable skills. "
        "It is considerable preparation.",
        "llm",
    )


def _with_user_skill(phrase):
    """EVIDENCE_DS plus one transferable element the person covers with their own `phrase`."""
    skill = SkillMatch(
        user_skill=phrase, element_id="2.C.3.a", element_name="Mathematics", importance=4.0
    )
    return _ev(transferable=[*EVIDENCE_DS.transferable, skill])


@pytest.mark.parametrize(
    ("phrase", "name", "titles"),
    [("transformer models", "Models", {OCC, "Models"}), ("survey design", "Design", {OCC})],
)
def test_a_name_inside_the_users_own_skill_phrase_is_accepted(phrase, name, titles):
    ev = _with_user_skill(phrase)
    text = f"Your {phrase.capitalize()} work carries over."
    names = [name, "Mathematics"]
    assert validate_explanation(text, ev, OCC, titles, element_names=names) == []


@pytest.mark.parametrize(
    "text",
    [
        "Your transformer models work carries over. Models also fit.",
        "Your survey design carries over. Design matters here.",
        "Design matters here.",
    ],
)
def test_the_name_on_its_own_is_still_rejected(text):
    ev = _with_user_skill("transformer models")
    ev = ev.model_copy(
        update={
            "transferable": [
                *ev.transferable,
                SkillMatch(
                    user_skill="survey design",
                    element_id="2.A.1.f",
                    element_name="Science",
                    importance=4.0,
                ),
            ]
        }
    )
    assert validate_explanation(text, ev, OCC, {OCC, "Models"}, element_names=["Design", "Science"])


def test_a_skill_that_is_only_the_name_covers_nothing():
    ev = _with_user_skill("Design")
    assert validate_explanation("Design helps.", ev, OCC, TITLES, element_names=["Design"])


def _json_failed():
    return GroqError(400, "Groq API returned 400", code="json_validate_failed")


async def test_a_reply_groq_could_not_make_into_json_is_asked_for_once_more():
    llm = FakeLlm(_json_failed(), reply(a=GOOD, b=GOOD))
    out = await explain_all(JOBS, TITLES, llm)
    assert {source for _, source in out.values()} == {"llm"} and len(llm.calls) == 2


@pytest.mark.parametrize("first", [_json_failed(), "not json"])
async def test_never_more_than_two_requests(first):
    llm = FakeLlm(first, _json_failed(), reply(a=GOOD, b=GOOD))
    out = await explain_all(JOBS, TITLES, llm)
    assert {source for _, source in out.values()} == {"template"} and len(llm.calls) == 2


async def test_any_other_400_is_not_retried():
    llm = FakeLlm(GroqError(400, "bad request", code="model_not_found"), reply(a=GOOD, b=GOOD))
    await explain_all(JOBS, TITLES, llm)
    assert len(llm.calls) == 1


def test_prompt_asks_for_two_friendly_sentences():
    p = EXPLANATION_SYSTEM_PROMPT
    for wanted in (
        "2 short sentences",
        "friendly",
        "their own words",
        "main thing to learn",
        "how much preparation",
        "only if there is room",
        "never as a list",
        "differently",
    ):
        assert wanted in p, wanted


def test_prompt_shows_several_sentence_shapes_to_vary():
    """One example alone was copied word for word into every explanation."""
    assert EXPLANATION_SYSTEM_PROMPT.count("[skill]") >= 3
    assert "carry straight over" not in EXPLANATION_SYSTEM_PROMPT


@pytest.mark.parametrize(
    ("said", "shown"),
    [
        (
            "Next is Science, and the career needs Considerable preparation.",
            "Next is Science, and the career needs considerable preparation.",
        ),
        (
            "Considerable preparation is needed. Considerable preparation helps.",
            "Considerable preparation is needed. Considerable preparation helps.",
        ),
    ],
)
def test_the_preparation_label_is_lower_case_inside_a_sentence(said, shown):
    assert _fill_copied_fields(said, EVIDENCE_DS) == shown


def test_prompt_asks_for_ordinary_words_in_lower_case():
    assert "lower case" in EXPLANATION_SYSTEM_PROMPT
