"""The PDF report over the v2 results, on the 30-occupation fixture. No network: course
search is faked and the LLM is absent. Text is read back out of the rendered PDF."""

import io
import re
import uuid

import pytest
from httpx import AsyncClient
from pypdf import PdfReader
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine import config as engine_config
from app.engine import evidence
from app.limiter import limiter
from app.models.recommendation import Recommendation
from app.routers import export
from app.schemas.engine import ResultsV2, SkillMatch
from app.services.courses.aggregator import CourseFetch
from app.services.courses.schemas import Course
from tests.conftest import PROFILE
from tests.ranking import each

pytestmark = pytest.mark.skipif(
    export._load_weasyprint() is None, reason="WeasyPrint system libraries not installed"
)

ATTRIBUTION = (
    "Includes information from O*NET (onetcenter.org) by the U.S. Department of Labor, "
    "Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license."
)

pytestmark = pytest.mark.usefixtures("basic_gaps")


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture(autouse=True)
def _strong_tier_exists(monkeypatch):
    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.0)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.9)


@pytest.fixture(autouse=True)
def _no_llm(monkeypatch):
    monkeypatch.setattr("app.budget.llm_or_none", lambda: None)


def _fake_courses(monkeypatch, *, duration: int | None) -> list[str]:
    calls: list[str] = []

    async def fake_fetch_courses(*, query_key, topic, phrase, db, teachers):
        calls.append(query_key)
        return CourseFetch(
            [
                Course(
                    title=f"{topic} basics",
                    url="https://example.com/c",
                    provider="youtube",
                    channel="Example",
                    description="d",
                    relevance_score=0.9,
                    rationale="r",
                    duration_minutes=duration,
                )
            ],
            False,
        )

    monkeypatch.setattr(evidence, "fetch_many", each(fake_fetch_courses))
    return calls


@pytest.fixture
def course_calls(monkeypatch) -> list[str]:
    return _fake_courses(monkeypatch, duration=30)


@pytest.fixture
async def rec(client: AsyncClient, db_with_fixture) -> dict:
    profile = await client.post("/api/profiles", json=PROFILE)
    assert profile.status_code == 201, profile.text
    resp = await client.post("/api/recommendations", json={"profile_id": profile.json()["id"]})
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _pdf_text(client: AsyncClient, rec_id: str) -> str:
    resp = await client.get(f"/api/recommendations/{rec_id}/pdf")
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")
    reader = PdfReader(io.BytesIO(resp.content))
    return re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in reader.pages))


def _has(text: str, needle: str) -> bool:
    """Whether `needle` is in `text`, ignoring case and whitespace (the PDF wraps and
    upper-cases headings, and text extraction turns a line break into a space)."""
    squash = lambda t: re.sub(r"\s+", "", t).casefold()  # noqa: E731
    return squash(needle) in squash(text)


def _tier(rec: dict, tier: str) -> list[dict]:
    return [c for c in rec["result"]["careers"] if c["tier"] == tier and not c["dismissed"]]


async def test_pdf_contains_attribution(client: AsyncClient, rec, course_calls):
    text = await _pdf_text(client, rec["id"])
    assert "O*NET" in text and "CC BY 4.0" in text
    assert _has(text, ATTRIBUTION)


async def test_pdf_shows_tiers_titles_and_explanations(client: AsyncClient, rec, course_calls):
    text = await _pdf_text(client, rec["id"])
    shown = [c for c in rec["result"]["careers"] if c["tier"] is not None]
    assert shown
    for c in shown:
        assert _has(text, c["title"])
        assert _has(text, c["evidence"]["job_zone_label"])
    assert _tier(rec, "strong")
    assert _has(text, "Strong fit")
    # No roadmap phases or week counts. The only percentages are Routes' shares of workers,
    # printed as "<level> (n%)" beside their source: never a fit score.
    assert not re.search(r"\bweeks?\b|\d+\s?w\b|roadmap", text, re.IGNORECASE)
    # Every "%" sits in a Routes "Usually: <level> (n%) \u00b7 <level> (n%)" line, never by a fit.
    # Each item is a short level name (no "%" or dot; a parenthetical such as "(e.g. law)" is
    # fine) then its share, and items join only with a dot, so a later "(n%)" outside a Routes
    # headline is not absorbed.
    item = r"(?:[^%()\u00b7]|\([^()%]*\)){1,90}?\((?:under 1|\d+)%\)"
    usually = re.compile(rf"Usually:\s*{item}(?:\s*\u00b7\s*{item})*")
    assert usually.search(text), "the fixture should show at least one Routes headline"
    rest = usually.sub("", text)
    stray = [rest[max(0, i - 80) : i + 20] for i, ch in enumerate(rest) if ch == "%"]
    assert not stray, stray


async def test_pdf_lists_gaps_with_the_required_level(client: AsyncClient, rec, course_calls):
    text = await _pdf_text(client, rec["id"])
    gaps = [g for c in _tier(rec, "strong") for g in c["evidence"]["gaps"]]
    assert gaps
    gap = next(g for g in gaps if g["level_required"] is not None)
    assert _has(text, gap["element_name"])
    assert _has(text, f"O*NET level required: {gap['level_required']:g}")


async def test_pdf_builds_missing_paths_for_strong_careers_only(
    client: AsyncClient, rec, course_calls
):
    assert all(c["path"] is None for c in rec["result"]["careers"])
    text = await _pdf_text(client, rec["id"])

    stored = (await client.get(f"/api/recommendations/{rec['id']}")).json()["result"]
    for c in stored["careers"]:
        if c["tier"] == "strong":
            assert c["path"] is not None
        else:
            assert c["path"] is None
    assert course_calls
    gaps = {g["element_id"] for c in _tier(rec, "strong") for g in c["evidence"]["gaps"]}
    assert {key.removeprefix("element:v3:") for key in course_calls} <= gaps
    # Each course's own length, never a total per gap (no invented durations, R26a).
    assert _has(text, "30 min")
    assert not _has(text, "based on course length")
    calls_after_first = len(course_calls)

    await _pdf_text(client, rec["id"])
    assert len(course_calls) == calls_after_first  # stored paths are reused


async def test_pdf_shows_a_stored_path_for_other_tiers(
    client: AsyncClient, db_with_fixture, course_calls, monkeypatch
):
    # The starting thresholds leave no strong career on this small fixture, so only
    # stretch and wildcard careers exist: none gets a path unless it is already stored.
    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.55)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.65)
    profile = await client.post("/api/profiles", json=PROFILE)
    rec = (
        await client.post("/api/recommendations", json={"profile_id": profile.json()["id"]})
    ).json()
    other = [c for c in rec["result"]["careers"] if c["tier"] in ("stretch", "wildcard")]
    assert other and not _tier(rec, "strong")
    code = other[0]["code"]
    path = await client.get(f"/api/recommendations/{rec['id']}/careers/{code}/path")
    assert path.status_code == 200
    step_title = path.json()[0]["courses"][0]["title"]
    calls_before = len(course_calls)

    text = await _pdf_text(client, rec["id"])

    assert _has(text, step_title)
    assert len(course_calls) == calls_before  # nothing else was built


async def test_pdf_has_no_time_when_course_length_is_unknown(client: AsyncClient, rec, monkeypatch):
    _fake_courses(monkeypatch, duration=None)
    text = await _pdf_text(client, rec["id"])
    assert not _has(text, "based on course length")
    assert not re.search(r"\b\d+\s?(?:h|hr|hours?|min|minutes?)\b", text)


async def test_pdf_leaves_out_dismissed_careers(client: AsyncClient, rec, course_calls):
    strong = _tier(rec, "strong")
    code, title = strong[0]["code"], strong[0]["title"]
    others = " ".join(c["explanation"] for c in rec["result"]["careers"] if c["code"] != code)
    assert title not in others
    steer = await client.post(
        f"/api/recommendations/{rec['id']}/steer", json={"code": code, "action": "less"}
    )
    assert steer.status_code == 200
    text = await _pdf_text(client, rec["id"])
    assert not _has(text, title)


async def test_pdf_lists_skills_not_matched_to_onet(
    client: AsyncClient, db_with_fixture, course_calls
):
    odd = "underwater basket weaving"
    profile = await client.post(
        "/api/profiles", json={**PROFILE, "skills": [*PROFILE["skills"], odd]}
    )
    rec = (
        await client.post("/api/recommendations", json={"profile_id": profile.json()["id"]})
    ).json()
    assert odd in rec["result"]["unmatched_skills"]
    text = await _pdf_text(client, rec["id"])
    assert _has(text, "Not matched to O*NET") and _has(text, odd)


async def test_pdf_for_an_unknown_recommendation_is_404(client: AsyncClient, db_with_fixture):
    resp = await client.get(f"/api/recommendations/{uuid.uuid4()}/pdf")
    assert resp.status_code == 404


async def test_pdf_for_a_pre_engine_result_is_409(
    client: AsyncClient, db: AsyncSession, db_with_fixture
):
    profile = (await client.post("/api/profiles", json=PROFILE)).json()
    old = Recommendation(
        profile_id=profile["id"], result={"ranked_careers": []}, model_used="old", steering=[]
    )
    db.add(old)
    await db.commit()
    resp = await client.get(f"/api/recommendations/{old.id}/pdf")
    assert resp.status_code == 409


async def test_report_lists_fields_of_study_when_there_is_no_education_data(
    client: AsyncClient, rec, course_calls
):
    from app.engine.routes import compose_routes
    from app.schemas.engine import ResultsV2

    results = ResultsV2.model_validate(rec["result"])
    shown = [c for c in results.careers if export._shown(c)]
    code = shown[0].code
    empty = compose_routes(
        title="T",
        family="Computing and maths",
        education={},
        training={},
        cips=[("11.0101", "Computer Science"), ("11.0104", "Informatics, General")],
        apprenticeships=[],
    )
    html = export.render_report(results, routes_by_code={code: empty}, generated_at="today")
    assert "No education data for this career in O*NET." in html
    assert "Fields of study that lead here" in html
    assert "Computer Science · Informatics, General" in html
    assert "Bachelor" not in html.split("Fields of study that lead here")[1].split("</section>")[0]
    assert html.count("Based on US data (O*NET)") == len(shown)


async def test_report_says_why_a_skills_led_career_is_shown_and_labels_knowledge(rec):
    results = ResultsV2.model_validate(rec["result"])
    shown = [c for c in results.careers if c.tier is not None]
    physics = SkillMatch(
        user_skill="mechanics", element_id="2.C.4.b", element_name="Physics", importance=4.0
    )
    shown[0].entry = "skills"
    shown[0].evidence.transferable = [physics]
    html = export.render_report(results, routes_by_code={}, generated_at="9 December 2026")
    assert html.count("Your skills fit; your interests point elsewhere.") == 1
    assert "(O*NET knowledge: Physics)" in html


async def test_report_says_basic_skills_are_not_listed_when_there_are_no_gaps(rec):
    results = ResultsV2.model_validate(rec["result"])
    for c in results.careers:
        c.evidence.gaps = []
    html = export.render_report(results, routes_by_code={}, generated_at="9 December 2026")
    assert "Basic skills such as reading, speaking and critical thinking are not listed." in html


async def test_report_says_interests_were_neutral_when_flat_interests_opened_the_door(rec):
    results = ResultsV2.model_validate(rec["result"])
    shown = [c for c in results.careers if c.tier is not None]
    shown[0].entry = "skills"
    shown[0].entry_reason = "flat_interests"
    html = export.render_report(results, routes_by_code={}, generated_at="9 December 2026")
    assert html.count("Picked from your skills; your interests were neutral.") == 1
    assert "your interests point elsewhere" not in html


async def test_report_leaves_out_the_interest_line_for_a_flat_interest_career(rec):
    results = ResultsV2.model_validate(rec["result"])
    shown = [c for c in results.careers if c.tier is not None]
    for c in shown:
        c.evidence.interest_codes = ["I"]
    plain = export.render_report(results, routes_by_code={}, generated_at="9 December 2026")
    assert plain.count("Matches your interest") == len(shown)
    for c in shown:
        c.entry, c.entry_reason = "skills", "flat_interests"
    html = export.render_report(results, routes_by_code={}, generated_at="9 December 2026")
    assert "Matches your interest" not in html
