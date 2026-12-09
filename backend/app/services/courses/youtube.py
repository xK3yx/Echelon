"""
YouTube Data API v3 provider for course recommendations.

Searches for *playlists* matching a career + skills query.  Playlists are
preferred over single videos because they typically represent full course
series rather than one-off clips, giving users a structured learning path.

Returns an empty list when the API key is not configured rather than
raising — the aggregator handles graceful degradation.
"""

from __future__ import annotations

import html
import logging
import math
import re

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
_PLAYLIST_ITEMS_URL = "https://www.googleapis.com/youtube/v3/playlistItems"
_MAX_RESULTS = 10
_PAGE_SIZE = 50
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


async def _playlist_video_ids(client: httpx.AsyncClient, playlist_id: str) -> list[str] | None:
    """Video ids of a playlist (one playlistItems call); None if over 50 items or on error."""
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
        if body.get("nextPageToken"):
            return None  # more than 50 items: do not guess a total
        return [i["contentDetails"]["videoId"] for i in body.get("items", [])]
    except Exception as exc:  # durations are optional; never fail the search
        logger.warning("youtube: playlist items failed for %s — %s", playlist_id, exc)
        return None


async def _video_seconds(client: httpx.AsyncClient, video_ids: list[str]) -> dict[str, int]:
    """Seconds per video id, in batches of 50. Missing, zero or unparseable ids are omitted."""
    out: dict[str, int] = {}
    for start in range(0, len(video_ids), _PAGE_SIZE):
        params = {
            "part": "contentDetails",
            "id": ",".join(video_ids[start : start + _PAGE_SIZE]),
            "key": settings.youtube_api_key,
        }
        try:
            resp = await client.get(_VIDEOS_URL, params=params)
            resp.raise_for_status()
            for item in resp.json().get("items", []):
                seconds = parse_iso_duration_seconds(item["contentDetails"]["duration"])
                if seconds is not None:
                    out[item["id"]] = seconds
        except Exception as exc:
            logger.warning("youtube: video durations failed — %s", exc)
    return out


async def _playlist_durations(playlist_ids: list[str]) -> dict[str, int | None]:
    """Playlist id -> total minutes (sum of its videos' seconds, rounded up once).

    None when the playlist has more than 50 items, any video's duration is unavailable,
    or any call fails. Quota: about 1 unit per playlist (playlistItems) plus 1 per 50
    videos (videos.list). Never raises.
    """
    result: dict[str, int | None] = dict.fromkeys(playlist_ids)
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            videos = {pid: await _playlist_video_ids(client, pid) for pid in playlist_ids}
            all_ids = list(dict.fromkeys(v for ids in videos.values() for v in ids or []))
            seconds = await _video_seconds(client, all_ids)
    except Exception as exc:
        logger.warning("youtube: duration lookup failed — %s", exc)
        return result
    for pid, ids in videos.items():
        if ids and all(v in seconds for v in ids):
            result[pid] = math.ceil(sum(seconds[v] for v in ids) / 60)
    return result


async def search_courses(career_name: str, gap_skills: list[str]) -> list[dict]:
    """
    Search YouTube for course/tutorial *playlists* relevant to *career_name*
    and the first few *gap_skills*.

    Returns a list of candidate dicts with keys:
        title, url, provider, thumbnail, channel, description, duration_minutes

    Returns [] if YOUTUBE_API_KEY is not set or on any API error.
    """
    if not settings.youtube_api_key:
        logger.info("youtube: YOUTUBE_API_KEY not set — skipping")
        return []

    # Use the top 3 gap skills in the query to keep it focused
    skill_fragment = ", ".join(gap_skills[:3]) if gap_skills else ""
    # "<skill> for <career>" keeps a broad skill name tied to the career.
    subject = f"{skill_fragment} for {career_name}" if skill_fragment else career_name
    query = f"{subject} full course playlist"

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

    durations = await _playlist_durations([c["url"].rsplit("=", 1)[-1] for c in candidates])
    for c in candidates:
        c["duration_minutes"] = durations.get(c["url"].rsplit("=", 1)[-1])

    logger.info("youtube: fetched %d playlist candidates for '%s'", len(candidates), career_name)
    return candidates
