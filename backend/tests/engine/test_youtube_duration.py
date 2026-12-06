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
        ("PT0S", 0),
        ("P1DT1H", 25 * 60),
        ("garbage", None),
        ("", None),
    ],
)
def test_parse_iso_duration_rounds_up(iso, minutes):
    assert youtube.parse_iso_duration_minutes(iso) == minutes


async def test_one_batched_videos_request_and_durations_attached(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json=_search_payload())
        assert request.url.path.endswith("/videos")
        assert request.url.params["part"] == "contentDetails"
        assert request.url.params["id"] == "PL1,PL2"
        return httpx.Response(
            200,
            json={
                "items": [
                    {"id": "PL1", "contentDetails": {"duration": "PT1H2M3S"}},
                    {"id": "PL2", "contentDetails": {"duration": "PT10M"}},
                ]
            },
        )

    _install(monkeypatch, handler)
    out = await youtube.search_courses("Data Scientist", ["Python"])
    assert [c["duration_minutes"] for c in out] == [63, 10]
    assert len(seen) == 2


async def test_duration_failure_never_fails_the_search(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json=_search_payload())
        return httpx.Response(500, text="boom")

    _install(monkeypatch, handler)
    out = await youtube.search_courses("Data Scientist", ["Python"])
    assert [c["url"] for c in out] == [
        "https://www.youtube.com/playlist?list=PL1",
        "https://www.youtube.com/playlist?list=PL2",
    ]
    assert all(c["duration_minutes"] is None for c in out)


async def test_unknown_ids_get_none(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json=_search_payload())
        return httpx.Response(
            200, json={"items": [{"id": "PL2", "contentDetails": {"duration": "PT5M"}}]}
        )

    _install(monkeypatch, handler)
    out = await youtube.search_courses("x", [])
    assert [c["duration_minutes"] for c in out] == [None, 5]
