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
from app.services.courses.quality import (
    clean_title,
    is_for_teachers,
    is_listing_page,
    is_school_syllabus,
)
from app.services.courses.ranker import rank_courses
from app.services.courses.schemas import Course

logger = logging.getLogger(__name__)


class CourseFetch(NamedTuple):
    courses: list[Course]
    # True when the ranker fell back to the unranked order. Such a list is not cached.
    fell_back: bool


def _dedup(candidates: list[dict], teachers: bool = False) -> list[dict]:
    """Keep what is worth showing, with a readable title: no school syllabus, search or
    catalogue page, URL that is not http(s), or (unless `teachers`) material for teachers.
    Then one per URL and one per title, keeping the first (YouTube takes priority)."""
    urls: set[str] = set()
    titles: set[str] = set()
    out: list[dict] = []
    for c in candidates:
        url = c.get("url")
        if not isinstance(url, str) or urlsplit(url.strip()).scheme.lower() not in {
            "http",
            "https",
        }:
            continue
        description = c.get("description") or ""
        title = clean_title(c.get("title") or "", url, description)
        if is_school_syllabus(c.get("title")) or is_listing_page(url):
            continue
        if not teachers and is_for_teachers(title, description):
            continue
        if url in urls or title.casefold() in titles:
            continue
        urls.add(url)
        titles.add(title.casefold())
        out.append({**c, "title": title})
    return out


async def get_courses(
    query_key: str,
    career_name: str,
    gap_skills: list[str],
    db: AsyncSession,
) -> list[Course]:
    """The ranked courses for a career and its gap skills (see `fetch_courses`)."""
    skills = ", ".join(gap_skills[:3])
    fetched = await fetch_courses(
        query_key=query_key,
        topic=skills or career_name,
        # "<skill> for <career>" keeps a broad skill name tied to the career.
        phrase=f"{skills} for {career_name}" if skills else career_name,
        db=db,
    )
    return fetched.courses


async def fetch_courses(
    *,
    query_key: str,
    topic: str,
    phrase: str,
    db: AsyncSession,
    teachers: bool = False,
) -> CourseFetch:
    """
    Return ranked courses about *topic*, found by searching for *phrase*, and whether the
    ranking fell back. `teachers` keeps material made for teachers.

    Checks the cache first.  On a miss, fetches from YouTube and Tavily in
    parallel, filters and deduplicates, ranks via LLM, stores in cache, and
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
        kept = [Course(**c) for c in cached.courses if not is_school_syllabus(c.get("title"))]
        return CourseFetch(kept, False)

    logger.info("course_cache: MISS for key=%s — fetching from providers", query_key)

    if not await try_spend(db):
        # Reported as a fallback so nothing stores the empty list.
        logger.info("course_aggregator: daily allowance used up, key=%s", query_key)
        return CourseFetch([], True)

    # ── 2. Parallel provider fetch ─────────────────────────────────────────
    yt_results, tv_results = await asyncio.gather(
        youtube.search_courses(phrase),
        tavily.search_courses(phrase),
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
    candidates = _dedup(list(yt_results) + list(tv_results), teachers)

    if not candidates:
        logger.info("course_aggregator: no candidates from any provider for key=%s", query_key)
        return CourseFetch([], False)

    # ── 3. LLM ranking ────────────────────────────────────────────────────
    provider_map = {c["url"]: c for c in candidates}
    courses, fell_back = await rank_courses(topic, candidates, provider_map)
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
