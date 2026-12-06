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
