"""
YouTube Data API v3 provider for course recommendations.

Searches for *playlists* matching a search phrase.  Playlists are
preferred over single videos because they typically represent full course
series rather than one-off clips, giving users a structured learning path.

Returns an empty list when the API key is not configured rather than
raising — the aggregator handles graceful degradation.
"""

from __future__ import annotations

import asyncio
import html
import logging
import math
import re
from typing import NamedTuple

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
_PLAYLIST_ITEMS_URL = "https://www.googleapis.com/youtube/v3/playlistItems"
_MAX_RESULTS = 10
_PAGE_SIZE = 50
# Videos of a playlist too long to total, looked up only to tell its language. They ride in
# the videos.list batches that already run.
_LANGUAGE_SAMPLE = 5
# Codes that say nothing about the language spoken.
_NO_LANGUAGE = {"zxx", "und", "mul", "mis"}
_ISO_DURATION = re.compile(
    r"^P(?:(?P<d>\d+)D)?(?:T(?:(?P<h>\d+)H)?(?:(?P<m>\d+)M)?(?:(?P<s>\d+)S)?)?$"
)


def parse_iso_duration_seconds(value: str) -> int | None:
    """Seconds in an ISO-8601 duration such as PT1H2M3S; None if unparseable or zero.

    Zero (PT0S, P0D) is what live or unknown videos report, so it is never real time.
    """
    match = _ISO_DURATION.match(value or "")
    if not match or not any(match.groupdict().values()):
        return None
    d, h, m, s = (int(match[k] or 0) for k in ("d", "h", "m", "s"))
    total = d * 86400 + h * 3600 + m * 60 + s
    return total or None


def parse_iso_duration_minutes(value: str) -> int | None:
    """Whole minutes (rounded up) for an ISO-8601 duration; None if unparseable or zero."""
    seconds = parse_iso_duration_seconds(value)
    return None if seconds is None else math.ceil(seconds / 60)


async def _playlist_video_ids(
    client: httpx.AsyncClient, playlist_id: str
) -> tuple[list[str], bool] | None:
    """The first page of a playlist's video ids (one playlistItems call) and whether that is
    all of them; None on error."""
    params = {
        "part": "contentDetails",
        "playlistId": playlist_id,
        "maxResults": _PAGE_SIZE,
        "key": settings.youtube_api_key,
    }
    try:
        resp = await client.get(_PLAYLIST_ITEMS_URL, params=params)
        resp.raise_for_status()
        body = resp.json()
        ids = [i["contentDetails"]["videoId"] for i in body.get("items", [])]
        return ids, not body.get("nextPageToken")
    except Exception as exc:  # details are optional; never fail the search
        logger.warning("youtube: playlist items failed for %s — %s", playlist_id, exc)
        return None


class _Video(NamedTuple):
    seconds: int | None  # None for a missing, zero or unparseable duration
    language: str | None  # two or three letter code; None when the video does not say


def _language(snippet: dict) -> str | None:
    tag = snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage") or ""
    code = tag.split("-")[0].lower()
    return code if code and code not in _NO_LANGUAGE else None


async def _video_batch(client: httpx.AsyncClient, video_ids: list[str]) -> dict[str, _Video]:
    params = {
        "part": "snippet,contentDetails",
        "id": ",".join(video_ids),
        "key": settings.youtube_api_key,
    }
    out: dict[str, _Video] = {}
    try:
        resp = await client.get(_VIDEOS_URL, params=params)
        resp.raise_for_status()
        for item in resp.json().get("items", []):
            out[item["id"]] = _Video(
                parse_iso_duration_seconds(item["contentDetails"]["duration"]),
                _language(item.get("snippet") or {}),
            )
    except Exception as exc:
        logger.warning("youtube: video details failed — %s", exc)
    return out


class _Playlist(NamedTuple):
    minutes: int | None
    mostly_not_english: bool


async def _playlist_details(playlist_ids: list[str]) -> dict[str, _Playlist]:
    """Playlist id -> its total minutes (sum of its videos' seconds, rounded up once) and
    whether most of the videos that name a language are not in English.

    Minutes is None when the playlist has more than 50 items, any video's duration is
    unavailable, or any call fails. Quota: about 1 unit per playlist (playlistItems) plus 1
    per 50 videos (videos.list). Never raises.
    """
    result = dict.fromkeys(playlist_ids, _Playlist(None, False))
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            pages = await asyncio.gather(
                *(_playlist_video_ids(client, pid) for pid in playlist_ids)
            )
            wanted: dict[str, list[str]] = {}
            complete: set[str] = set()
            for pid, page in zip(playlist_ids, pages, strict=True):
                if page is None:
                    continue
                ids, is_all = page
                wanted[pid] = ids if is_all else ids[:_LANGUAGE_SAMPLE]
                if is_all:
                    complete.add(pid)
            all_ids = list(dict.fromkeys(v for ids in wanted.values() for v in ids))
            batches = await asyncio.gather(
                *(
                    _video_batch(client, all_ids[start : start + _PAGE_SIZE])
                    for start in range(0, len(all_ids), _PAGE_SIZE)
                )
            )
    except Exception as exc:
        logger.warning("youtube: playlist lookup failed — %s", exc)
        return result
    videos = {vid: video for batch in batches for vid, video in batch.items()}
    for pid, ids in wanted.items():
        seconds = [videos[v].seconds if v in videos else None for v in ids]
        minutes = None
        if pid in complete and ids and all(s is not None for s in seconds):
            minutes = math.ceil(sum(seconds) / 60)
        languages = [videos[v].language for v in ids if v in videos and videos[v].language]
        foreign = sum(code != "en" for code in languages)
        result[pid] = _Playlist(minutes, foreign * 2 > len(languages))
    return result


async def search_courses(phrase: str) -> list[dict]:
    """
    Search YouTube for course/tutorial *playlists* about *phrase*.

    Returns a list of candidate dicts with keys:
        title, url, provider, thumbnail, channel, description, duration_minutes

    Returns [] if YOUTUBE_API_KEY is not set or on any API error.
    """
    if not settings.youtube_api_key:
        logger.info("youtube: YOUTUBE_API_KEY not set — skipping")
        return []

    query = f"{phrase} full course playlist"

    params = {
        "part": "snippet",
        "q": query,
        "type": "playlist",
        "maxResults": _MAX_RESULTS,
        # `relevance` is YouTube's quality signal — combines view count,
        # engagement, and freshness.  No videoDuration filter (only valid
        # for type=video).
        "order": "relevance",
        "relevanceLanguage": "en",
        "key": settings.youtube_api_key,
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(_SEARCH_URL, params=params)
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "youtube: API error %d — %s", exc.response.status_code, exc.response.text[:200]
        )
        return []
    except httpx.RequestError as exc:
        logger.warning("youtube: request error — %s", exc)
        return []

    items = resp.json().get("items", [])
    candidates: list[dict] = []

    for item in items:
        playlist_id = item.get("id", {}).get("playlistId", "")
        if not playlist_id:
            continue
        snippet = item.get("snippet", {})
        thumbnails = snippet.get("thumbnails", {})
        thumb = (
            thumbnails.get("high", {}).get("url")
            or thumbnails.get("medium", {}).get("url")
            or thumbnails.get("default", {}).get("url")
        )
        candidates.append(
            {
                # The search API HTML-escapes snippet text (&#39; for an apostrophe).
                "title": html.unescape(snippet.get("title", "")),
                "url": f"https://www.youtube.com/playlist?list={playlist_id}",
                "provider": "youtube",
                "thumbnail": thumb,
                "channel": html.unescape(snippet.get("channelTitle", "")),
                "description": html.unescape(snippet.get("description", ""))[:300],
                "duration_minutes": None,
            }
        )

    details = await _playlist_details([c["url"].rsplit("=", 1)[-1] for c in candidates])
    english: list[dict] = []
    for c in candidates:
        playlist = details[c["url"].rsplit("=", 1)[-1]]
        if not playlist.mostly_not_english:
            english.append({**c, "duration_minutes": playlist.minutes})
    candidates = english

    logger.info("youtube: fetched %d playlist candidates for '%s'", len(candidates), phrase)
    return candidates
