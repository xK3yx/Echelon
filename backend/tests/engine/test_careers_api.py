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


async def test_routes_endpoint_returns_the_routes_for_a_known_code(
    client: AsyncClient, db_with_fixture
):
    resp = await client.get("/api/careers/15-1252.00/routes")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {
        "levels",
        "distribution",
        "ladder",
        "apprenticeship",
        "training",
        "licence_note",
        "source_note",
        "empty",
        "fields",
        "specialisations",
        "more_fields",
    }
    assert body["levels"][0]["bucket"] == "Bachelor's"
    assert body["empty"] is False and body["source_note"] == "O*NET, US data"
    again = await client.get("/api/careers/15-1252.00/routes")
    assert again.json() == body


async def test_routes_endpoint_for_electricians_has_an_apprenticeship(
    client: AsyncClient, db_with_fixture
):
    body = (await client.get("/api/careers/47-2111.00/routes")).json()
    assert body["apprenticeship"]["titles"] and body["licence_note"] is True
    assert body["apprenticeship"]["years_min"] is None


async def test_routes_endpoint_unknown_code_is_404(client: AsyncClient, db_with_fixture):
    resp = await client.get("/api/careers/00-0000.00/routes")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"
