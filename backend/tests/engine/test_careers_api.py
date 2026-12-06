"""GET /api/careers/{code}: the O*NET occupation, from the 30-occupation fixture."""

from httpx import AsyncClient

from app.engine.evidence import JOB_ZONE_LABELS


async def test_get_career_returns_the_onet_occupation(client: AsyncClient, db_with_fixture):
    resp = await client.get("/api/careers/15-2051.00")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {
        "code",
        "title",
        "family",
        "description",
        "tasks",
        "job_zone",
        "job_zone_label",
    }
    assert body["code"] == "15-2051.00"
    assert body["title"] == "Data Scientists"
    assert body["family"] == "Computing and maths"
    assert body["description"]
    assert isinstance(body["tasks"], list) and body["tasks"]
    assert body["job_zone_label"] == JOB_ZONE_LABELS[body["job_zone"]]


async def test_get_career_unknown_code_is_404(client: AsyncClient, db_with_fixture):
    resp = await client.get("/api/careers/00-0000.00")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


async def test_the_old_career_list_is_gone(client: AsyncClient, db_with_fixture):
    assert (await client.get("/api/careers")).status_code in (404, 405)
