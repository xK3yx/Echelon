"""
Course recommendation aggregator.

Orchestrates:
  1. Cache lookup (CourseCache by query_key)
  2. Parallel provider fetch (YouTube + Tavily) with URL-level dedup (http(s) only)
  3. One LLM ranking for every list being built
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
    is_not_english,
    is_school_syllabus,
)
from app.services.courses.ranker import rank_many
from app.services.courses.schemas import Course

logger = logging.getLogger(__name__)


class CourseFetch(NamedTuple):
    courses: list[Course]
    # True when the ranker fell back to the unranked order. Such a list is not cached.
    fell_back: bool


def _dedup(candidates: list[dict], teachers: bool = False) -> list[dict]:
    """Keep what is worth showing, with a readable title: no school syllabus, search or
    catalogue page, URL that is not http(s), course in another language than English, or
    (unless `teachers`) material for teachers.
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
        if is_not_english(c.get("title") or "", url):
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


class CourseRequest(NamedTuple):
    query_key: str
    topic: str
    phrase: str
    # Keeps material made for teachers.
    teachers: bool = False


async def fetch_courses(
    *,
    query_key: str,
    topic: str,
    phrase: str,
    db: AsyncSession,
    teachers: bool = False,
) -> CourseFetch:
    """Ranked courses about *topic*, found by searching for *phrase* (see `fetch_many`)."""
    fetched = await fetch_many([CourseRequest(query_key, topic, phrase, teachers)], db)
    return fetched[0]


async def _search(phrase: str) -> list[dict]:
    """YouTube and Tavily results together; YouTube first so it survives dedup."""
    results = await asyncio.gather(
        youtube.search_courses(phrase),
        tavily.search_courses(phrase),
        return_exceptions=True,
    )
    found: list[dict] = []
    for name, result in zip(("youtube", "tavily"), results, strict=True):
        if isinstance(result, BaseException):
            logger.warning("course_aggregator: %s raised %s", name, result)
        else:
            found.extend(result)
    return found


async def fetch_many(requests: list[CourseRequest], db: AsyncSession) -> list[CourseFetch]:
    """
    Ranked courses for every request, in order, each with whether its ranking fell back.

    Cached lists are returned as they are. All the others are searched at the same time, then
    ranked by one LLM request, and each is cached under its own key. An unranked fallback is
    returned but not cached. The session is only ever used here, one statement at a time.
    """
    # ── 1. Cache lookup ────────────────────────────────────────────────────
    now = datetime.now(UTC)
    rows = await db.execute(
        select(CourseCache).where(
            CourseCache.query_key.in_([r.query_key for r in requests]),
            CourseCache.expires_at > now,
        )
    )
    cached = {row.query_key: row.courses for row in rows.scalars()}
    done: dict[str, CourseFetch] = {}
    misses: list[CourseRequest] = []
    for request in requests:
        key = request.query_key
        if key in cached:
            logger.info("course_cache: HIT for key=%s", key)
            # Lists cached before the syllabus filter are cleaned on the way out.
            kept = [Course(**c) for c in cached[key] if not is_school_syllabus(c.get("title"))]
            done[key] = CourseFetch(kept, False)
        else:
            logger.info("course_cache: MISS for key=%s — fetching from providers", key)
            misses.append(request)

    paid: list[CourseRequest] = []
    for request in misses:
        if await try_spend(db):
            paid.append(request)
        else:
            # Reported as a fallback so nothing stores the empty list.
            logger.info("course_aggregator: daily allowance used up, key=%s", request.query_key)
            done[request.query_key] = CourseFetch([], True)

    # ── 2. Every provider fetch at once ────────────────────────────────────
    found = await asyncio.gather(*(_search(r.phrase) for r in paid))
    to_rank: list[tuple[CourseRequest, list[dict]]] = []
    for request, results in zip(paid, found, strict=True):
        candidates = _dedup(results, request.teachers)
        if candidates:
            to_rank.append((request, candidates))
        else:
            logger.info("course_aggregator: no candidates for key=%s", request.query_key)
            done[request.query_key] = CourseFetch([], False)

    # ── 3. One LLM ranking for all of them ─────────────────────────────────
    ranked = await rank_many([(r.topic, candidates) for r, candidates in to_rank])

    # ── 4. Cache writes ────────────────────────────────────────────────────
    expires_at = now + timedelta(days=settings.course_cache_ttl_days)
    stored = False
    for (request, _), (courses, fell_back) in zip(to_rank, ranked, strict=True):
        key = request.query_key
        done[key] = CourseFetch(courses, fell_back)
        if fell_back:
            logger.info("course_cache: not caching the unranked fallback for key=%s", key)
            continue
        # An upsert, so two first-time builds of the same key cannot collide on the unique key.
        stmt = insert(CourseCache).values(
            query_key=key,
            courses=[c.to_dict() for c in courses],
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
        stored = True
        logger.info("course_cache: stored %d courses for key=%s", len(courses), key)
    if stored:
        await db.commit()
    return [done[r.query_key] for r in requests]
