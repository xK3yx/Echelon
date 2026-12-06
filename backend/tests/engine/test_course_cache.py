import json

from app.services.courses import aggregator, ranker, tavily, youtube
from app.services.courses.schemas import Course

CAND = {
    "title": "T",
    "url": "https://www.youtube.com/playlist?list=PL1",
    "provider": "youtube",
    "thumbnail": None,
    "channel": "c",
    "description": "d",
    "duration_minutes": 90,
}


async def _no_tavily(*_a, **_k):
    return [
        {
            "title": "W",
            "url": "https://web/x",
            "provider": "tavily",
            "thumbnail": None,
            "channel": "web",
            "description": "d",
        }
    ]


async def _yt(*_a, **_k):
    return [dict(CAND)]


def test_course_duration_defaults_to_none():
    c = Course(
        title="t",
        url="u",
        provider="tavily",
        channel="c",
        description="d",
        relevance_score=0.1,
        rationale="r",
    )
    assert c.duration_minutes is None
    assert c.to_dict()["duration_minutes"] is None


async def test_duration_survives_fallback_ranking_and_cache(monkeypatch, session_factory):
    async def boom(**_k):
        raise RuntimeError("llm down")

    monkeypatch.setattr(youtube, "search_courses", _yt)
    monkeypatch.setattr(tavily, "search_courses", _no_tavily)
    monkeypatch.setattr(ranker.groq, "chat_completion", boom)
    async with session_factory() as db:
        first = await aggregator.get_courses(
            query_key="q|1", career_name="X", gap_skills=["a"], db=db
        )
        cached = await aggregator.get_courses(
            query_key="q|1", career_name="X", gap_skills=["a"], db=db
        )
    by_url = {c.url: c.duration_minutes for c in first}
    assert by_url == {CAND["url"]: 90, "https://web/x": None}
    assert {c.url: c.duration_minutes for c in cached} == by_url


async def test_duration_survives_llm_ranking(monkeypatch, session_factory):
    async def llm(**_k):
        body = {
            "ranked": [
                {"title": "T", "url": CAND["url"], "relevance_score": 0.9, "rationale": "r"},
                {"title": "W", "url": "https://web/x", "relevance_score": 0.5, "rationale": "r"},
            ]
        }
        return {"choices": [{"message": {"content": json.dumps(body)}}]}

    monkeypatch.setattr(youtube, "search_courses", _yt)
    monkeypatch.setattr(tavily, "search_courses", _no_tavily)
    monkeypatch.setattr(ranker.groq, "chat_completion", llm)
    async with session_factory() as db:
        out = await aggregator.get_courses(query_key="q|2", career_name="X", gap_skills=[], db=db)
    assert [c.duration_minutes for c in out] == [90, None]


async def _boom(**_k):
    raise RuntimeError("429 rate limited")


async def test_rank_courses_reports_that_it_fell_back(monkeypatch):
    monkeypatch.setattr(ranker.groq, "chat_completion", _boom)
    courses, fell_back = await ranker.rank_courses("X", ["a"], [dict(CAND)], {CAND["url"]: CAND})
    assert fell_back is True
    assert [c.url for c in courses] == [CAND["url"]]


async def test_rank_courses_reports_a_real_ranking(monkeypatch):
    async def llm(**_k):
        body = {
            "ranked": [{"title": "T", "url": CAND["url"], "relevance_score": 0.9, "rationale": "r"}]
        }
        return {"choices": [{"message": {"content": json.dumps(body)}}]}

    monkeypatch.setattr(ranker.groq, "chat_completion", llm)
    courses, fell_back = await ranker.rank_courses("X", ["a"], [dict(CAND)], {CAND["url"]: CAND})
    assert fell_back is False and len(courses) == 1


async def test_a_fallback_ranking_is_not_cached(monkeypatch, session_factory):
    from sqlalchemy import select

    from app.models.course import CourseCache

    monkeypatch.setattr(youtube, "search_courses", _yt)
    monkeypatch.setattr(tavily, "search_courses", _no_tavily)
    monkeypatch.setattr(ranker.groq, "chat_completion", _boom)
    async with session_factory() as db:
        fetched = await aggregator.fetch_courses(
            query_key="q|fallback", career_name="X", gap_skills=["a"], db=db
        )
        row = await db.scalar(select(CourseCache).where(CourseCache.query_key == "q|fallback"))
    assert fetched.fell_back is True and fetched.courses
    assert row is None, "a fallback ranking must not be cached for a week"


async def test_a_real_ranking_is_cached_and_reported_as_ranked(monkeypatch, session_factory):
    async def llm(**_k):
        body = {
            "ranked": [{"title": "T", "url": CAND["url"], "relevance_score": 0.9, "rationale": "r"}]
        }
        return {"choices": [{"message": {"content": json.dumps(body)}}]}

    monkeypatch.setattr(youtube, "search_courses", _yt)
    monkeypatch.setattr(tavily, "search_courses", _no_tavily)
    monkeypatch.setattr(ranker.groq, "chat_completion", llm)
    async with session_factory() as db:
        first = await aggregator.fetch_courses(
            query_key="q|ranked", career_name="X", gap_skills=["a"], db=db
        )
        monkeypatch.setattr(ranker.groq, "chat_completion", _boom)
        cached = await aggregator.fetch_courses(
            query_key="q|ranked", career_name="X", gap_skills=["a"], db=db
        )
    assert first.fell_back is False and cached.fell_back is False
    assert [c.url for c in cached.courses] == [c.url for c in first.courses]


def test_dedup_keeps_only_http_and_https_urls():
    cands = [
        {"url": "javascript:alert(1)"},
        {"url": " JavaScript:alert(1)"},
        {"url": "data:text/html,x"},
        {"url": "https://a/1"},
        {"url": "http://b/2"},
        {"url": "https://a/1"},
        {"url": None},
    ]
    assert [c["url"] for c in aggregator._dedup(cands)] == ["https://a/1", "http://b/2"]


async def test_two_cold_builds_of_the_same_key_do_not_collide(monkeypatch, session_factory):
    import asyncio

    arrived = 0
    both_ranking = asyncio.Event()

    async def llm(**_k):
        nonlocal arrived
        arrived += 1
        if arrived == 2:
            both_ranking.set()
        await asyncio.wait_for(both_ranking.wait(), timeout=5)
        body = {
            "ranked": [{"title": "T", "url": CAND["url"], "relevance_score": 0.9, "rationale": "r"}]
        }
        return {"choices": [{"message": {"content": json.dumps(body)}}]}

    monkeypatch.setattr(youtube, "search_courses", _yt)
    monkeypatch.setattr(tavily, "search_courses", _no_tavily)
    monkeypatch.setattr(ranker.groq, "chat_completion", llm)

    async def build():
        async with session_factory() as db:
            return await aggregator.get_courses(
                query_key="q|race", career_name="X", gap_skills=["a"], db=db
            )

    first, second = await asyncio.gather(build(), build())
    assert [c.url for c in first] == [c.url for c in second] == [CAND["url"]]
