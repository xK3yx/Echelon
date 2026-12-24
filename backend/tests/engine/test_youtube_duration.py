import httpx
import pytest

from app.services.courses import youtube


def _install(monkeypatch, handler):
    real = httpx.AsyncClient
    monkeypatch.setattr(
        youtube.httpx,
        "AsyncClient",
        lambda **kw: real(transport=httpx.MockTransport(handler), **kw),
    )
    monkeypatch.setattr(youtube.settings, "youtube_api_key", "test-key")


def _search_payload():
    return {
        "items": [
            {
                "id": {"playlistId": pid},
                "snippet": {"title": pid, "channelTitle": "c", "description": "d"},
            }
            for pid in ("PL1", "PL2")
        ]
    }


@pytest.mark.parametrize(
    "iso,minutes",
    [
        ("PT1H2M3S", 63),
        ("PT45M", 45),
        ("PT30S", 1),
        ("PT1H", 60),
        ("PT0S", None),
        ("P1DT1H", 25 * 60),
        ("garbage", None),
        ("", None),
    ],
)
def test_parse_iso_duration_rounds_up(iso, minutes):
    assert youtube.parse_iso_duration_minutes(iso) == minutes


def _handler(
    items_by_playlist, durations, seen=None, fail_playlist=None, next_page=(), languages=None
):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        path = request.url.path
        if path.endswith("/search"):
            return httpx.Response(200, json=_search_payload())
        if path.endswith("/playlistItems"):
            pid = request.url.params["playlistId"]
            assert request.url.params["part"] == "contentDetails"
            assert request.url.params["maxResults"] == "50"
            if pid == fail_playlist:
                return httpx.Response(500, text="boom")
            body = {"items": [{"contentDetails": {"videoId": v}} for v in items_by_playlist[pid]]}
            if pid in next_page:
                body["nextPageToken"] = "NEXT"
            return httpx.Response(200, json=body)
        assert path.endswith("/videos")
        assert request.url.params["part"] == "snippet,contentDetails"
        ids = request.url.params["id"].split(",")
        assert len(ids) <= 50
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": v,
                        "snippet": (languages or {}).get(v, {}),
                        "contentDetails": {"duration": durations[v]},
                    }
                    for v in ids
                    if v in durations
                ]
            },
        )

    return handler


async def test_playlist_duration_is_sum_of_videos_rounded_up_once(monkeypatch):
    seen = []
    items = {"PL1": ["a", "b"], "PL2": ["c"]}
    durations = {"a": "PT10M30S", "b": "PT20M40S", "c": "PT5M"}
    _install(monkeypatch, _handler(items, durations, seen))
    out = await youtube.search_courses("Python for Data Scientist")
    # 630s + 1240s = 1870s -> 32 min
    assert [c["duration_minutes"] for c in out] == [32, 5]
    # search + 2 playlistItems + ONE batched videos call
    assert sorted(r.url.path.rsplit("/", 1)[-1] for r in seen) == [
        "playlistItems",
        "playlistItems",
        "search",
        "videos",
    ]


async def test_total_is_rounded_not_each_video(monkeypatch):
    items = {"PL1": ["a", "b"], "PL2": ["c"]}
    durations = {"a": "PT1M1S", "b": "PT1M1S", "c": "PT1M"}
    _install(monkeypatch, _handler(items, durations))
    out = await youtube.search_courses("x")
    # 122s -> 3 min (per-video rounding would give 4)
    assert [c["duration_minutes"] for c in out] == [3, 1]


async def test_playlist_over_fifty_items_gets_none(monkeypatch):
    items = {"PL1": [f"v{i}" for i in range(50)], "PL2": ["c"]}
    durations = {**{f"v{i}": "PT1M" for i in range(50)}, "c": "PT5M"}
    _install(monkeypatch, _handler(items, durations, next_page={"PL1"}))
    out = await youtube.search_courses("x")
    assert [c["duration_minutes"] for c in out] == [None, 5]


async def test_missing_video_duration_gives_none_for_that_playlist(monkeypatch):
    items = {"PL1": ["a", "gone"], "PL2": ["c"]}
    durations = {"a": "PT10M", "c": "PT5M"}
    _install(monkeypatch, _handler(items, durations))
    out = await youtube.search_courses("x")
    assert [c["duration_minutes"] for c in out] == [None, 5]


async def test_unparseable_or_live_video_gives_none(monkeypatch):
    items = {"PL1": ["a", "live"], "PL2": ["c"]}
    durations = {"a": "PT10M", "live": "P0D", "c": "PT5M"}
    _install(monkeypatch, _handler(items, durations))
    out = await youtube.search_courses("x")
    assert [c["duration_minutes"] for c in out] == [None, 5]


async def test_playlist_items_error_gives_none_others_still_get_durations(monkeypatch):
    items = {"PL1": ["a"], "PL2": ["c"]}
    durations = {"a": "PT10M", "c": "PT5M"}
    _install(monkeypatch, _handler(items, durations, fail_playlist="PL1"))
    out = await youtube.search_courses("x")
    assert [c["duration_minutes"] for c in out] == [None, 5]


async def test_video_ids_are_chunked_into_batches_of_fifty(monkeypatch):
    seen = []
    items = {"PL1": [f"a{i}" for i in range(50)], "PL2": [f"b{i}" for i in range(20)]}
    durations = {v: "PT1M" for vs in items.values() for v in vs}
    _install(monkeypatch, _handler(items, durations, seen))
    out = await youtube.search_courses("x")
    assert [c["duration_minutes"] for c in out] == [50, 20]
    assert sum(r.url.path.endswith("/videos") for r in seen) == 2


async def test_videos_failure_never_fails_the_search(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json=_search_payload())
        if request.url.path.endswith("/playlistItems"):
            return httpx.Response(200, json={"items": [{"contentDetails": {"videoId": "a"}}]})
        return httpx.Response(500, text="boom")

    _install(monkeypatch, handler)
    out = await youtube.search_courses("x")
    assert len(out) == 2 and all(c["duration_minutes"] is None for c in out)


async def test_search_failure_of_everything_still_returns_candidates(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json=_search_payload())
        return httpx.Response(500, text="boom")

    _install(monkeypatch, handler)
    out = await youtube.search_courses("x")
    assert [c["duration_minutes"] for c in out] == [None, None]


async def test_titles_and_text_are_html_unescaped(monkeypatch):
    """The search API returns HTML entities in snippets, e.g. &#39; for an apostrophe."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            snippet = {
                "title": "Beginner&#39;s Python &amp; SQL",
                "channelTitle": "Tom &quot;Codes&quot;",
                "description": "Learn &lt;fast&gt;",
            }
            return httpx.Response(
                200, json={"items": [{"id": {"playlistId": "PL1"}, "snippet": snippet}]}
            )
        return httpx.Response(500, text="boom")

    _install(monkeypatch, handler)
    [c] = await youtube.search_courses("x")
    assert c["title"] == "Beginner's Python & SQL"
    assert c["channel"] == 'Tom "Codes"'
    assert c["description"] == "Learn <fast>"


def _audio(code):
    return {"defaultAudioLanguage": code}


@pytest.mark.parametrize(
    "languages, kept",
    [
        ({"a": _audio("hi"), "b": _audio("hi"), "c": _audio("en")}, ["PL2"]),
        ({"a": {"defaultLanguage": "ur"}, "c": _audio("en-GB")}, ["PL2"]),
        ({"a": _audio("hi"), "b": _audio("en-US")}, ["PL1", "PL2"]),  # half is not mostly
        ({"a": _audio("zxx"), "b": _audio("und")}, ["PL1", "PL2"]),  # says nothing
        ({}, ["PL1", "PL2"]),
    ],
)
async def test_a_playlist_mostly_not_in_english_is_dropped(monkeypatch, languages, kept):
    items = {"PL1": ["a", "b"], "PL2": ["c"]}
    durations = dict.fromkeys("abc", "PT5M")
    _install(monkeypatch, _handler(items, durations, languages=languages))
    out = await youtube.search_courses("x")
    assert [c["title"] for c in out] == kept


async def test_a_long_playlist_is_judged_on_a_sample_without_another_call(monkeypatch):
    seen = []
    items = {"PL1": [f"v{i}" for i in range(50)], "PL2": ["c"]}
    durations = {**{f"v{i}": "PT1M" for i in range(50)}, "c": "PT5M"}
    languages = {f"v{i}": _audio("hi") for i in range(50)}
    _install(
        monkeypatch,
        _handler(items, durations, seen, next_page={"PL1"}, languages=languages),
    )
    out = await youtube.search_courses("x")
    assert [c["title"] for c in out] == ["PL2"]
    assert sum(r.url.path.endswith("/videos") for r in seen) == 1
