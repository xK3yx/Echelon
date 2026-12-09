"""
Course recommendation aggregator.

Orchestrates:
  1. Cache lookup (CourseCache by query_key)
  2. Parallel provider fetch (YouTube + Tavily) with URL-level dedup (http(s) only)
  3. LLM ranking
  4. Cache write (an upsert; skipped when the ranking fell back)

Returns an empty list gracefully when no providers are configured (both
API keys absent) — the frontend renders a "no courses available" state.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import UTC, datetime, timedelta
from typing import NamedTuple
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.budget import try_spend
from app.config import settings
from app.models.course import CourseCache
from app.services.courses import tavily, youtube
from app.services.courses.ranker import rank_courses
from app.services.courses.schemas import Course

logger = logging.getLogger(__name__)

# Titles made for a school syllabus, which a gap-skill search easily drifts into.
_SCHOOL_SYLLABUS = re.compile(
    r"\b(?:CBSE|ICSE|GCSE|class[ -]?(?:9|1[0-2])(?!-)|grade[ -]?(?:1[0-2]|[1-9])(?!-)"
    r"|o[ -]level|a[ -]level(?!\s+of\b))s?\b",
    re.IGNORECASE,
)


def _is_school_syllabus(title: object) -> bool:
    return isinstance(title, str) and _SCHOOL_SYLLABUS.search(title) is not None


class CourseFetch(NamedTuple):
    courses: list[Course]
    # True when the ranker fell back to the unranked order. Such a list is not cached.
    fell_back: bool


def _dedup(candidates: list[dict]) -> list[dict]:
    """Drop school-syllabus titles and URLs that are not http(s), then duplicate URLs, keeping
    the first occurrence (YouTube takes priority)."""
    seen: set[str] = set()
    out: list[dict] = []
    for c in candidates:
        url = c.get("url")
        if _is_school_syllabus(c.get("title")):
            continue
        if not isinstance(url, str) or urlsplit(url.strip()).scheme.lower() not in {
            "http",
            "https",
        }:
            continue
        if url not in seen:
            seen.add(url)
            out.append(c)
    return out


async def get_courses(
    query_key: str,
    career_name: str,
    gap_skills: list[str],
    db: AsyncSession,
) -> list[Course]:
    """The ranked courses for *query_key* (see `fetch_courses`)."""
    fetched = await fetch_courses(
        query_key=query_key, career_name=career_name, gap_skills=gap_skills, db=db
    )
    return fetched.courses


async def fetch_courses(
    query_key: str,
    career_name: str,
    gap_skills: list[str],
    db: AsyncSession,
) -> CourseFetch:
    """
    Return ranked course recommendations for *query_key*, and whether the ranking fell back.

    Checks the cache first.  On a miss, fetches from YouTube and Tavily in
    parallel, deduplicates by URL, ranks via LLM, stores in cache, and
    returns the result. An unranked fallback is returned but not cached.
    """
    # ── 1. Cache lookup ────────────────────────────────────────────────────
    now = datetime.now(UTC)
    cached_row = await db.execute(
        select(CourseCache).where(
            CourseCache.query_key == query_key,
            CourseCache.expires_at > now,
        )
    )
    cached = cached_row.scalar_one_or_none()
    if cached is not None:
        logger.info("course_cache: HIT for key=%s", query_key)
        # Lists cached before the syllabus filter are cleaned on the way out.
        kept = [Course(**c) for c in cached.courses if not _is_school_syllabus(c.get("title"))]
        return CourseFetch(kept, False)

    logger.info("course_cache: MISS for key=%s — fetching from providers", query_key)

    if not await try_spend(db):
        # Reported as a fallback so nothing stores the empty list.
        logger.info("course_aggregator: daily allowance used up, key=%s", query_key)
        return CourseFetch([], True)

    # ── 2. Parallel provider fetch ─────────────────────────────────────────
    yt_results, tv_results = await asyncio.gather(
        youtube.search_courses(career_name, gap_skills),
        tavily.search_courses(career_name, gap_skills),
        return_exceptions=True,
    )

    # gather with return_exceptions=True — convert any unexpected exceptions to []
    if isinstance(yt_results, BaseException):
        logger.warning("course_aggregator: youtube raised %s", yt_results)
        yt_results = []
    if isinstance(tv_results, BaseException):
        logger.warning("course_aggregator: tavily raised %s", tv_results)
        tv_results = []

    # YouTube first so its results survive dedup when both return the same URL
    candidates = _dedup(list(yt_results) + list(tv_results))

    if not candidates:
        logger.info("course_aggregator: no candidates from any provider for key=%s", query_key)
        return CourseFetch([], False)

    # ── 3. LLM ranking ────────────────────────────────────────────────────
    provider_map = {c["url"]: c for c in candidates}
    courses, fell_back = await rank_courses(career_name, gap_skills, candidates, provider_map)
    if fell_back:
        logger.info("course_cache: not caching the unranked fallback for key=%s", query_key)
        return CourseFetch(courses, True)

    # ── 4. Cache write ─────────────────────────────────────────────────────
    # An upsert, so two first-time builds of the same key cannot collide on the unique key.
    expires_at = now + timedelta(days=settings.course_cache_ttl_days)
    course_dicts = [c.to_dict() for c in courses]
    stmt = insert(CourseCache).values(
        query_key=query_key,
        courses=course_dicts,
        fetched_at=now,
        expires_at=expires_at,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[CourseCache.query_key],
        set_={
            "courses": stmt.excluded.courses,
            "fetched_at": stmt.excluded.fetched_at,
            "expires_at": stmt.excluded.expires_at,
        },
    )
    await db.execute(stmt)
    await db.commit()
    logger.info(
        "course_cache: stored %d courses for key=%s, expires=%s",
        len(courses),
        query_key,
        expires_at.date(),
    )
    return CourseFetch(courses, False)
