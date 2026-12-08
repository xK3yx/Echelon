"""Rate limits key on the real visitor, not on the hosting proxy."""

import re
import uuid
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.config import settings
from app.database import get_db
from app.limiter import limiter
from app.main import app

DOCKERFILE = Path(__file__).resolve().parent.parent / "Dockerfile.production"


def _trusted_proxies() -> str:
    return re.search(r'ENV FORWARDED_ALLOW_IPS="([^"]+)"', DOCKERFILE.read_text()).group(1)


@pytest.fixture
async def proxied(db):
    """The app behind uvicorn's proxy-header handling, as the production image runs it."""

    async def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    limiter.reset()
    wrapped = ProxyHeadersMiddleware(app, trusted_hosts=_trusted_proxies())
    transport = ASGITransport(app=wrapped, client=("10.0.0.5", 4000))
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
    limiter.reset()


async def _post(client: AsyncClient, headers: dict) -> int:
    body = {"profile_id": str(uuid.uuid4())}
    return (await client.post("/api/recommendations", json=body, headers=headers)).status_code


async def _assert_separate_buckets(client: AsyncClient, first: dict, second: dict) -> None:
    for _ in range(20):
        assert await _post(client, first) != 429
    assert await _post(client, first) == 429
    assert await _post(client, second) != 429


async def test_forwarded_for_separates_visitors(proxied):
    await _assert_separate_buckets(
        proxied, {"X-Forwarded-For": "203.0.113.7"}, {"X-Forwarded-For": "198.51.100.9"}
    )


async def test_forged_forwarded_for_does_not_open_a_new_bucket(proxied):
    for i in range(20):
        await _post(proxied, {"X-Forwarded-For": f"192.0.2.{i}, 203.0.113.7"})
    assert await _post(proxied, {"X-Forwarded-For": "192.0.2.200, 203.0.113.7"}) == 429


async def test_configured_edge_header_wins_over_the_shared_edge_address(proxied, monkeypatch):
    monkeypatch.setattr(settings, "client_ip_header", "CF-Connecting-IP")
    edge = "203.0.113.7, 104.16.0.1"  # visitor, then a public edge shared by everyone
    await _assert_separate_buckets(
        proxied,
        {"X-Forwarded-For": edge, "CF-Connecting-IP": "203.0.113.7"},
        {"X-Forwarded-For": edge, "CF-Connecting-IP": "198.51.100.9"},
    )


async def test_edge_header_is_ignored_unless_configured(proxied):
    for i in range(20):
        await _post(proxied, {"CF-Connecting-IP": f"192.0.2.{i}"})
    assert await _post(proxied, {"CF-Connecting-IP": "192.0.2.200"}) == 429
