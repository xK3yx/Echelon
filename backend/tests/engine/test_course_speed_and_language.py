"""Courses are in English, and a path's gaps are searched at once and ranked in one request."""

import asyncio

import pytest
from sqlalchemy import select

from app.config import settings
from app.engine import evidence
from app.models.course import CourseCache
from app.services.courses import aggregator, ranker, tavily, youtube
from tests.engine.conftest import EVIDENCE_DS, OCC
from tests.ranking import rank_all, ranking_reply, sections

NOT_ENGLISH = [
    ("Excel Full Course in Hindi", "https://www.youtube.com/playlist?list=1"),
    ("Accounting course in Urdu", "https://www.youtube.com/playlist?list=2"),
    ("Python Tutorial (Hindi)", "https://www.youtube.com/playlist?list=3"),
    ("Digital Marketing | Urdu/Hindi", "https://www.youtube.com/playlist?list=4"),
    ("Economics in Tamil for beginners", "https://www.youtube.com/playlist?list=5"),
    ("English grammar in Hindi", "https://www.youtube.com/playlist?list=6"),
    ("अर्थशास्त्र का पूरा कोर्स", "https://www.youtube.com/playlist?list=7"),
    ("Курс по экономике для начинающих", "https://www.udemy.com/course/econ/"),
    ("Grundlagen der Wirtschaft", "https://www.coursera.org/de-DE/learn/grundlagen"),
    ("Fundamentos de economia", "https://es.coursera.org/learn/economia"),
    ("Curso de economia", "https://www.coursera.org/learn/economia?hl=es"),
    ("Aprende a programar", "https://www.freecodecamp.org/espanol/news/curso/"),
]

ENGLISH = [
    ("Accounting basics", "https://www.coursera.org/learn/accounting"),
    ("Spanish for beginners", "https://www.udemy.com/course/spanish/"),
    ("Hindi for beginners: speak from day one", "https://www.udemy.com/course/hindi/"),
    ("How to introduce yourself in French", "https://www.youtube.com/playlist?list=8"),
    ("Everyday phrases in Arabic", "https://www.youtube.com/playlist?list=9"),
    ("Learn German online", "https://www.coursera.org/learn/german"),
    ("Negotiation (ἀγορά) essentials", "https://www.edx.org/learn/negotiation/x"),
    ("Sales training", "https://in.linkedin.com/learning/sales-training"),
    ("Sales course", "https://uk.linkedin.com/learning/sales-course"),
    ("Intro to programming", "https://cs.stanford.edu/people/course"),
    ("Python course", "https://cs.harvard.edu/python/intro"),
    ("Calming a customer", "https://example.org/de-escalation-training"),
    ("Computing basics", "https://example.org/it-fundamentals"),
    ("Building without code", "https://example.org/no-code-course"),
    ("Trends in Japanese Management", "https://www.coursera.org/learn/japanese-management"),
    ("Foundations in Chinese Medicine", "https://www.edx.org/learn/medicine/x"),
]


def _cand(title, url, provider="youtube"):
    return {
        "title": title,
        "url": url,
        "provider": provider,
        "thumbnail": None,
        "channel": "c",
        "description": "d",
        "duration_minutes": None,
    }


@pytest.mark.parametrize("title, url", NOT_ENGLISH)
def test_a_course_in_another_language_is_dropped(title, url):
    assert aggregator._dedup([_cand(title, url)]) == []


@pytest.mark.parametrize("title, url", ENGLISH)
def test_an_english_course_is_kept_even_when_it_teaches_a_language(title, url):
    assert len(aggregator._dedup([_cand(title, url)])) == 1


def test_the_ranker_is_told_to_pick_english_courses_only():
    system = ranker._build_messages([("a", [_cand("t", "https://x/1")])])[0]["content"]
    assert "taught in English" in system


class Providers:
    """YouTube and web search that only answer once every gap has asked, and one ranker."""

    def __init__(self, gaps: int) -> None:
        self.gaps = gaps
        self.arrived = {"youtube": 0, "web": 0}
        self.everyone = asyncio.Event()
        self.ranked: list[str] = []
        self.reply = None

    async def _wait(self, kind):
        self.arrived[kind] += 1
        n = self.arrived[kind]
        if all(count == self.gaps for count in self.arrived.values()):
            self.everyone.set()
        await asyncio.wait_for(self.everyone.wait(), timeout=5)
        return n

    async def youtube(self, phrase):
        n = await self._wait("youtube")
        return [_cand(f"Video {n}", f"https://www.youtube.com/playlist?list=PL{n}")]

    async def web(self, phrase):
        n = await self._wait("web")
        return [_cand(f"Web {n}", f"https://example.org/learn/{n}", "tavily")]

    async def rank(self, *, messages, **_kw):
        self.ranked.append(messages[-1]["content"])
        return self.reply(messages) if self.reply else rank_all(messages)


@pytest.fixture
def providers(monkeypatch):
    fake = Providers(gaps=len(EVIDENCE_DS.gaps))
    monkeypatch.setattr(youtube, "search_courses", fake.youtube)
    monkeypatch.setattr(tavily, "search_courses", fake.web)
    monkeypatch.setattr(ranker.groq, "chat_completion", fake.rank)
    monkeypatch.setattr(settings, "daily_ai_request_cap", 1000)
    return fake


async def _cached_keys(db):
    return sorted((await db.execute(select(CourseCache.query_key))).scalars().all())


async def test_every_gap_is_searched_at_once_and_ranked_in_one_request(providers, session_factory):
    async with session_factory() as db:
        path = await evidence.build_learning_path(OCC["15-2051.00"], EVIDENCE_DS, db)
        keys = await _cached_keys(db)
    assert len(providers.ranked) == 1 and len(sections(providers.ranked[0])) == 3
    assert [len(s.courses) for s in path.steps] == [2, 2, 2] and not path.fell_back
    assert keys == sorted(f"element:v3:{g.element_id}" for g in EVIDENCE_DS.gaps)


async def test_one_gap_the_ranking_misses_is_unranked_and_not_cached(providers, session_factory):
    def two_of_three(messages):
        picks = [{"n": 1, "score": 0.9, "why": "r"}]
        return ranking_reply({"1": picks, "2": "nonsense", "3": picks})

    providers.reply = two_of_three
    async with session_factory() as db:
        path = await evidence.build_learning_path(OCC["15-2051.00"], EVIDENCE_DS, db)
        keys = await _cached_keys(db)
    assert path.fell_back
    assert [len(s.courses) for s in path.steps] == [1, 2, 1]
    assert path.steps[1].courses[0].rationale.startswith("Ranking unavailable")
    assert path.steps[0].courses[0].rationale == "r"
    missed = f"element:v3:{EVIDENCE_DS.gaps[1].element_id}"
    assert len(keys) == 2 and missed not in keys


async def test_a_reply_that_is_not_json_leaves_every_gap_unranked(providers, session_factory):
    providers.reply = lambda _m: {"choices": [{"message": {"content": "sorry"}}]}
    async with session_factory() as db:
        path = await evidence.build_learning_path(OCC["15-2051.00"], EVIDENCE_DS, db)
        assert await _cached_keys(db) == []
    assert path.fell_back and all(s.courses for s in path.steps)


def test_the_one_request_stays_small():
    wide = [
        _cand(f"A fairly long course title number {i}", f"https://x.org/learn/{i}" + "p" * 60)
        | {"description": "d" * 300, "provider": "youtube" if i < 10 else "tavily"}
        for i in range(18)
    ]
    messages = ranker._build_messages([(f"Skill {n}", wide) for n in range(5)])
    size = sum(len(m["content"]) for m in messages)
    assert size < 14_000, size  # about 3,500 tokens, under Groq's 8,000 a minute
    assert "number 10" in messages[-1]["content"], "web results are still offered"
