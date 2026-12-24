"""What a learning path searches for, what it keeps, and what it shows."""

import gzip
import json
from pathlib import Path

import pytest

from app.config import Settings, settings
from app.engine import evidence
from app.services.courses import aggregator, ranker, tavily, youtube
from app.services.courses.phrases import SEARCH_PHRASES
from app.services.courses.quality import clean_title, is_listing_page
from tests.engine.conftest import EVIDENCE_DS, OCC

SNAPSHOT = Path(__file__).resolve().parents[2] / "data" / "onet" / "onet_snapshot.json.gz"


def test_every_element_that_can_be_a_gap_has_a_search_phrase():
    with gzip.open(SNAPSHOT, "rt", encoding="utf-8") as fh:
        ids = {e["id"] for e in json.load(fh)["elements"]}
    specialist = ids - evidence.BASIC_ELEMENTS
    assert len(specialist) == 54
    assert specialist - set(SEARCH_PHRASES) == set()
    assert set(SEARCH_PHRASES) - specialist == set()
    assert SEARCH_PHRASES["2.C.1.c"] == "accounting and economics basics for beginners"


def test_courses_are_kept_for_thirty_days_by_default(monkeypatch):
    monkeypatch.delenv("COURSE_CACHE_TTL_DAYS", raising=False)
    assert Settings(_env_file=None).course_cache_ttl_days == 30


# The kinds of result seen on the live site.
LISTINGS = [
    "https://www.coursera.org/courses?query=reading%20comprehension",
    "https://www.coursera.org/search?query=active+listening",
    "https://www.coursera.org/browse/business",
    "https://www.coursera.org/courses",
    "https://www.udemy.com/topic/critical-thinking/",
    "https://www.udemy.com/courses/business/sales/",
    "https://www.edx.org/learn/accounting",
    "https://www.linkedin.com/learning/topics/negotiation",
    "https://www.youtube.com/results?search_query=accounting",
    "https://www.skillshare.com/en/browse/productivity",
    "https://www.datacamp.com/category/python",
    "https://www.udemy.com/",
]
COURSES = [
    "https://www.coursera.org/learn/wharton-accounting",
    "https://www.coursera.org/specializations/accounting-fundamentals",
    "https://www.udemy.com/course/accounting-for-beginners/",
    "https://www.edx.org/learn/accounting/babson-college-financial-accounting",
    "https://www.linkedin.com/learning/accounting-foundations",
    "https://www.youtube.com/playlist?list=PL123",
    "https://www.youtube.com/watch?v=abc",
    "https://www.pluralsight.com/courses/accounting-fundamentals",
]


@pytest.mark.parametrize("url", LISTINGS)
def test_search_topic_and_catalogue_pages_are_not_courses(url):
    assert is_listing_page(url)


@pytest.mark.parametrize("url", COURSES)
def test_course_pages_are_kept(url):
    assert not is_listing_page(url)


@pytest.mark.parametrize(
    "title, url, description, expected",
    [
        ("Accounting Basics | Udemy", "https://u/x", "", "Accounting Basics"),
        ("Accounting Basics | Coursera", "https://u/x", "", "Accounting Basics"),
        ("Accounting Basics - Online Course | edX", "https://u/x", "", "Accounting Basics - Online Course"),  # noqa: E501
        (
            "https://www.coursera.org/learn/wharton-accounting",
            "https://www.coursera.org/learn/wharton-accounting",
            "Skip to content\n# Introduction to Financial Accounting\nLearn the basics.",
            "Introduction to Financial Accounting",
        ),
        (
            "https://www.udemy.com/course/active-listening-skills/",
            "https://www.udemy.com/course/active-listening-skills/",
            "No heading here.",
            "Active listening skills",
        ),
        ("www.coursera.org/learn/negotiation", "https://www.coursera.org/learn/negotiation", "", "Negotiation"),  # noqa: E501
        ("", "https://example.com/courses/basic_bookkeeping.html", "", "Basic bookkeeping"),
        ("Intro to C# | Udemy", "https://u/x", "", "Intro to C#"),
        ("ASP.NET/C# tutorial", "https://u/x", "", "ASP.NET/C# tutorial"),
    ],
)  # fmt: skip
def test_titles_never_show_a_url_or_a_site_name(title, url, description, expected):
    assert clean_title(title, url, description) == expected


def _cand(title, url, description="d", provider="tavily"):
    return {
        "title": title,
        "url": url,
        "provider": provider,
        "thumbnail": None,
        "channel": "c",
        "description": description,
        "duration_minutes": None,
    }


FOR_TEACHERS = [
    _cand("Active Listening Strategies for Teachers", "https://a/1"),
    _cand("Teaching Reading Comprehension in the Classroom", "https://a/2"),
    _cand("Critical thinking lesson plans", "https://a/3"),
    _cand("Note taking", "https://a/4", "A course for classroom teachers."),
]


def test_material_for_teachers_is_dropped_unless_the_gap_is_teaching():
    kept = _cand("Active listening at work", "https://a/5", "Taught by instructors.")
    assert aggregator._dedup([*FOR_TEACHERS, kept]) == [kept]
    assert len(aggregator._dedup([*FOR_TEACHERS, kept], teachers=True)) == 5


def test_listing_pages_and_repeated_titles_are_dropped():
    candidates = [
        _cand("Coursera courses", LISTINGS[0]),
        _cand("Coursera courses", LISTINGS[1]),
        _cand("Sales basics | Udemy", "https://www.udemy.com/course/sales-basics/"),
        _cand("sales basics", "https://www.coursera.org/learn/sales-basics"),
    ]
    assert [(c["title"], c["url"]) for c in aggregator._dedup(candidates)] == [
        ("Sales basics", "https://www.udemy.com/course/sales-basics/")
    ]


class Providers:
    """Fake YouTube, web search and ranker, counting what each was asked."""

    def __init__(self) -> None:
        self.searches: list[str] = []
        self.rankings: list[float] = []

    async def youtube(self, phrase):
        self.searches.append(phrase)
        n = len(self.searches)
        return [
            _cand(f"Course {n}", f"https://www.youtube.com/playlist?list=PL{n}", provider="youtube")
        ]

    async def web(self, phrase):
        return []

    async def rank(self, *, model, messages, temperature, max_tokens, response_format=None):
        self.rankings.append(temperature)
        urls = [w for w in messages[-1]["content"].split("'") if w.startswith("https://")]
        ranked = [
            {"title": "ignored", "url": u, "relevance_score": 0.9, "rationale": "r"} for u in urls
        ]
        return {"choices": [{"message": {"content": json.dumps({"ranked": ranked})}}]}


@pytest.fixture
def providers(monkeypatch):
    fake = Providers()
    monkeypatch.setattr(youtube, "search_courses", fake.youtube)
    monkeypatch.setattr(tavily, "search_courses", fake.web)
    monkeypatch.setattr(ranker.groq, "chat_completion", fake.rank)
    monkeypatch.setattr(settings, "daily_ai_request_cap", 1000)
    return fake


async def test_a_second_career_with_the_same_gap_costs_nothing(providers, session_factory):
    other = next(o for code, o in OCC.items() if code != "15-2051.00")
    async with session_factory() as db:
        first, _ = await evidence.build_learning_path(OCC["15-2051.00"], EVIDENCE_DS, db)
        asked = (len(providers.searches), len(providers.rankings))
        second, _ = await evidence.build_learning_path(other, EVIDENCE_DS, db)
    assert asked == (3, 3) and providers.searches[0] == SEARCH_PHRASES["2.C.1.c"]
    assert (len(providers.searches), len(providers.rankings)) == asked
    assert [s.courses for s in second] == [s.courses for s in first]
    assert set(providers.rankings) == {0.0}
    assert [s.courses[0].title for s in first] == ["Course 1", "Course 2", "Course 3"]


async def test_a_pdf_of_cached_courses_makes_no_request(
    client, db_with_fixture, providers, basic_gaps, monkeypatch
):
    from app.engine import config as engine_config
    from tests.conftest import PROFILE

    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.0)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.9)
    monkeypatch.setattr("app.budget.llm_or_none", lambda: None)
    profile = (await client.post("/api/profiles", json=PROFILE)).json()["id"]

    async def export(refresh: bool) -> None:
        rec = await client.post(
            "/api/recommendations", json={"profile_id": profile, "refresh": refresh}
        )
        pdf = await client.get(f"/api/recommendations/{rec.json()['id']}/pdf")
        assert pdf.status_code == 200, pdf.text

    await export(False)
    asked = (len(providers.searches), len(providers.rankings))
    assert asked[0] > 0
    await export(True)  # a new result, so its paths are built again, from the cache
    assert (len(providers.searches), len(providers.rankings)) == asked
