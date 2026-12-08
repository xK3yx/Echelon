import json

import pytest

from app.engine.explain import explain, template_explanation, validate_explanation
from app.llm.client import GroqError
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
        self.calls.append({"messages": messages, "max_tokens": max_tokens, "t": temperature})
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


async def test_falls_back_to_template_after_two_bad_answers():
    llm = FakeLlm(always="It takes 9 months.")
    text, source = await explain(EVIDENCE_DS, OCC, TITLES, llm)
    assert source == "template" and "9" not in text
    assert len(llm.calls) == 2


async def test_good_first_answer_is_used():
    good = f"{len(EVIDENCE_DS.transferable)} of your skills carry over."
    llm = FakeLlm(f"  {good}\n")
    assert await explain(EVIDENCE_DS, OCC, TITLES, llm) == (good, "llm")
    call = llm.calls[0]
    assert call["max_tokens"] == 90 and call["t"] == 0.2
    sent = json.dumps(call["messages"])
    assert OCC in sent and "unmatched_skills" in sent


async def test_retry_after_bad_then_good_lists_problems():
    good = f"{len(EVIDENCE_DS.transferable)} of your skills carry over."
    llm = FakeLlm("It takes 9 months.", good)
    assert await explain(EVIDENCE_DS, OCC, TITLES, llm) == (good, "llm")
    assert "9" in llm.calls[1]["messages"][-1]["content"]


@pytest.mark.parametrize("exc", [GroqError(429, "rate limited"), TimeoutError(), RuntimeError("x")])
async def test_llm_exception_falls_back_at_once_without_a_retry(exc):
    llm = FakeLlm(exc)
    text, source = await explain(EVIDENCE_DS, OCC, TITLES, llm)
    assert source == "template" and text == template_explanation(EVIDENCE_DS, OCC)
    assert len(llm.calls) == 1


async def test_no_llm_uses_template():
    text, source = await explain(EVIDENCE_DS, OCC, TITLES, None)
    assert source == "template" and text == template_explanation(EVIDENCE_DS, OCC)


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


async def test_the_llm_gets_the_user_skill_count_and_no_job_zone_or_letters():
    good = "Two of your skills carry over."
    llm = FakeLlm(good)
    ev = _ev(
        transferable=[
            _match("Python", "2.B.3.e", "Programming", 4.5),
            _match("Python", "2.C.3.a", "Computers and Electronics", 4.2),
            _match("statistics", "2.A.1.e", "Mathematics", 4.0),
        ],
        interest_codes=["I"],
    )
    assert await explain(ev, OCC, TITLES, llm) == (good, "llm")
    system, user = (m["content"] for m in llm.calls[0]["messages"])
    sent = json.loads(user.split("Evidence:\n", 1)[1])
    assert sent["user_skill_count"] == 2
    assert "job_zone" not in sent and sent["job_zone_label"] == ev.job_zone_label
    assert "interest_codes" not in sent and sent["interests"] == ["Investigative"]
    assert "job_zone_label" in system and "user_skill_count" in system
    assert "RIASEC letter" in system and 'never write "job zone"' in system.lower()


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
