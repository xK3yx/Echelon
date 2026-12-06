import uuid

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.career import Career

# ---------------------------------------------------------------------------
# Shared payload helpers
# ---------------------------------------------------------------------------

STYLE_IDS = [
    "1.D.1.a",
    "1.D.1.c",
    "1.D.1.d",
    "1.D.1.i",
    "1.D.2.c",
    "1.D.2.d",
    "1.D.2.e",
    "1.D.2.f",
]

VALID_PROFILE = {
    "skills": ["Python", "SQL"],
    "education_level": "bachelors",
    "interest_answers": None,
    "riasec_direct": {"R": 2, "I": 7, "A": 3, "S": 4, "E": 5, "C": 6},
    "work_styles": {sid: 3 for sid in STYLE_IDS},
}


def _career_fixture(suffix: str) -> Career:
    return Career(
        id=uuid.uuid4(),
        name=f"Test Career {suffix}",
        slug=f"test-career-{suffix}",
        description="A career used in tests.",
        required_skills=["Python"],
        optional_skills=["Docker"],
        personality_fit={
            "openness": 65,
            "conscientiousness": 80,
            "extraversion": 35,
            "agreeableness": 55,
            "neuroticism": 30,
        },
        difficulty="medium",
        growth_potential="high",
        category="Software Engineering",
        source="manual",
        verified=True,
    )


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


async def test_health(client: AsyncClient):
    response = await client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "2.3.0"


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------


async def test_create_profile(client: AsyncClient):
    response = await client.post("/api/profiles", json=VALID_PROFILE)
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {
        "id",
        "skills",
        "riasec",
        "interest_answers",
        "work_styles",
        "education_level",
        "created_at",
    }
    assert body["skills"] == ["Python", "SQL"]
    assert body["education_level"] == "bachelors"
    assert body["riasec"] == {"R": 2.0, "I": 7.0, "A": 3.0, "S": 4.0, "E": 5.0, "C": 6.0}
    assert body["interest_answers"] is None
    assert body["work_styles"]["1.D.1.a"] == 3


async def test_get_profile(client: AsyncClient):
    create = await client.post("/api/profiles", json=VALID_PROFILE)
    assert create.status_code == 201
    profile_id = create.json()["id"]

    get = await client.get(f"/api/profiles/{profile_id}")
    assert get.status_code == 200
    assert get.json()["id"] == profile_id
    assert get.json()["riasec"]["I"] == 7.0


async def test_get_profile_not_found(client: AsyncClient):
    response = await client.get(f"/api/profiles/{uuid.uuid4()}")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"


async def test_create_profile_skills_may_be_empty_and_are_deduplicated(client: AsyncClient):
    r = await client.post("/api/profiles", json={**VALID_PROFILE, "skills": []})
    assert r.status_code == 201 and r.json()["skills"] == []
    r = await client.post(
        "/api/profiles", json={**VALID_PROFILE, "skills": [" Python ", "python", "SQL"]}
    )
    assert r.status_code == 201 and r.json()["skills"] == ["Python", "SQL"]


async def test_create_profile_invalid_education_rejected(client: AsyncClient):
    payload = {**VALID_PROFILE, "education_level": "kindergarten"}
    response = await client.post("/api/profiles", json=payload)
    assert response.status_code == 422


async def test_profile_requires_one_interest_source(client: AsyncClient):
    r = await client.post(
        "/api/profiles", json={**VALID_PROFILE, "interest_answers": None, "riasec_direct": None}
    )
    assert r.status_code == 422


async def test_profile_rejects_both_interest_sources(client: AsyncClient):
    r = await client.post("/api/profiles", json={**VALID_PROFILE, "interest_answers": {"q01": 2}})
    assert r.status_code == 422


async def test_riasec_direct_out_of_range_rejected(client: AsyncClient):
    bad = {**VALID_PROFILE["riasec_direct"], "R": 8}
    r = await client.post("/api/profiles", json={**VALID_PROFILE, "riasec_direct": bad})
    assert r.status_code == 422


async def test_work_styles_must_cover_every_style(client: AsyncClient):
    partial = {k: v for k, v in VALID_PROFILE["work_styles"].items() if k != "1.D.1.a"}
    r = await client.post("/api/profiles", json={**VALID_PROFILE, "work_styles": partial})
    assert r.status_code == 422


async def test_work_styles_reject_unknown_id_and_out_of_range(client: AsyncClient):
    unknown = {**VALID_PROFILE["work_styles"], "9.Z.9.z": 3}
    r = await client.post("/api/profiles", json={**VALID_PROFILE, "work_styles": unknown})
    assert r.status_code == 422
    high = {**VALID_PROFILE["work_styles"], "1.D.1.a": 6}
    r = await client.post("/api/profiles", json={**VALID_PROFILE, "work_styles": high})
    assert r.status_code == 422


async def test_interest_answers_rejected_when_questionnaire_is_empty(client: AsyncClient):
    payload = {**VALID_PROFILE, "riasec_direct": None, "interest_answers": {"q01": 2}}
    r = await client.post("/api/profiles", json=payload)
    assert r.status_code == 422


async def test_empty_interest_answers_rejected_when_questionnaire_is_empty(client: AsyncClient):
    payload = {**VALID_PROFILE, "riasec_direct": None, "interest_answers": {}}
    r = await client.post("/api/profiles", json=payload)
    assert r.status_code == 422


async def test_interest_answers_are_scored_against_the_questionnaire(
    client: AsyncClient, monkeypatch
):
    from app.routers import profiles as profiles_router

    fake = {
        "source": "test",
        "items": [
            {"id": "a", "text": "A", "area": "R"},
            {"id": "b", "text": "B", "area": "R"},
            {"id": "c", "text": "C", "area": "I"},
        ],
    }
    monkeypatch.setattr(profiles_router, "load_questionnaire", lambda: fake)
    base = {**VALID_PROFILE, "riasec_direct": None}

    ok = await client.post(
        "/api/profiles", json={**base, "interest_answers": {"a": 2, "b": 0, "c": 2}}
    )
    assert ok.status_code == 201
    body = ok.json()
    assert body["riasec"]["R"] == 4.0 and body["riasec"]["I"] == 7.0
    assert body["riasec"]["A"] == 4.0
    assert body["interest_answers"] == {"a": 2, "b": 0, "c": 2}

    for bad in ({"a": 2, "b": 0}, {"a": 2, "b": 0, "c": 2, "z": 1}, {}):
        r = await client.post("/api/profiles", json={**base, "interest_answers": bad})
        assert r.status_code == 422


async def test_questionnaire_endpoint(client: AsyncClient):
    r = await client.get("/api/profiles/questionnaire")
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "direct" and body["items"] == []
    assert {"id": "1.D.1.a", "name": "Innovation"} in body["work_styles"]
    assert [w["id"] for w in body["work_styles"]] == sorted(STYLE_IDS)


# ---------------------------------------------------------------------------
# Careers
# ---------------------------------------------------------------------------


async def test_list_careers(client: AsyncClient, db: AsyncSession):
    tag = uuid.uuid4().hex[:8]
    career = _career_fixture(tag)
    db.add(career)
    await db.commit()

    response = await client.get("/api/careers")
    assert response.status_code == 200
    slugs = [c["slug"] for c in response.json()]
    assert f"test-career-{tag}" in slugs

    await db.delete(career)
    await db.commit()


async def test_get_career_by_slug(client: AsyncClient, db: AsyncSession):
    tag = uuid.uuid4().hex[:8]
    career = _career_fixture(tag)
    db.add(career)
    await db.commit()

    response = await client.get(f"/api/careers/test-career-{tag}")
    assert response.status_code == 200
    body = response.json()
    assert body["slug"] == f"test-career-{tag}"
    assert body["difficulty"] == "medium"
    assert body["growth_potential"] == "high"
    assert isinstance(body["required_skills"], list)
    assert body["source"] == "manual"
    assert body["verified"] is True
    assert body["onet_soc_code"] is None
    assert body["external_url"] is None

    await db.delete(career)
    await db.commit()


async def test_get_career_not_found(client: AsyncClient):
    response = await client.get("/api/careers/this-career-does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"


# ---------------------------------------------------------------------------
# Recommendations — error-path smoke tests (no real Groq call needed)
# ---------------------------------------------------------------------------


async def test_recommendation_profile_not_found(client: AsyncClient):
    payload = {"profile_id": str(uuid.uuid4()), "refresh": False}
    response = await client.post("/api/recommendations", json=payload)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_recommendation_missing_groq_key_returns_502(
    client: AsyncClient, db: AsyncSession, monkeypatch
):
    """When GROQ_API_KEY is empty the pipeline raises GroqError; expect 502."""
    import app.config as cfg

    monkeypatch.setattr(cfg.settings, "groq_api_key", "")

    # Create a real profile + seed one career so Stage 1 has data
    tag = uuid.uuid4().hex[:8]
    career = _career_fixture(tag)
    db.add(career)
    await db.commit()

    create = await client.post("/api/profiles", json=VALID_PROFILE)
    assert create.status_code == 201
    profile_id = create.json()["id"]

    response = await client.post(
        "/api/recommendations", json={"profile_id": profile_id, "refresh": True}
    )
    assert response.status_code == 502

    await db.delete(career)
    await db.commit()


async def test_get_recommendation_not_found(client: AsyncClient):
    response = await client.get(f"/api/recommendations/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
