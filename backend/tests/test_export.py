"""PDF export: the 503 path and lazy WeasyPrint import, and the report in the star-chart world
(Routes, the static chart, local type, nothing from Find openings)."""

import io
import pathlib
import re
import subprocess
import sys
import uuid

import pytest
from httpx import AsyncClient
from pypdf import PdfReader

from app.engine import config as engine_config
from app.engine import normalise
from app.engine.families import FAMILIES
from app.engine.load import load_onet_if_empty
from app.limiter import limiter
from app.routers import export
from app.schemas.engine import PathStep, ResultsV2
from app.services import report_chart
from tests.engine.conftest import FIXTURE
from tests.engine.test_recommendations_api import PROFILE

_BACKEND_DIR = pathlib.Path(__file__).resolve().parent.parent


async def test_export_pdf_503_when_weasyprint_unavailable(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(export, "_load_weasyprint", lambda: None)

    response = await client.get(f"/api/recommendations/{uuid.uuid4()}/pdf")

    assert response.status_code == 503


def test_app_startup_does_not_import_weasyprint():
    # A fresh interpreter: importing the whole app must not pull in WeasyPrint
    # (and with it Cairo/Pango) — it is loaded on the first PDF request.
    code = "import sys, app.main; print('weasyprint' in sys.modules)"
    out = subprocess.run(
        [sys.executable, "-c", code],
        cwd=_BACKEND_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.strip().splitlines()[-1] == "False"


# ── The report in the star-chart world (Task 10) ─────────────────────────────────────────────

needs_weasyprint = pytest.mark.skipif(
    export._load_weasyprint() is None, reason="WeasyPrint system libraries not installed"
)


@pytest.fixture
async def db_with_fixture(session_factory):
    normalise.reset_cache()
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as session:
        yield session
    normalise.reset_cache()


@pytest.fixture
async def rec(client: AsyncClient, db_with_fixture, monkeypatch) -> dict:
    limiter.reset()
    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.0)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.9)
    monkeypatch.setattr("app.routers.recommendations.llm_or_none", lambda: None)

    async def no_paths(*args, **kwargs):  # learning paths are not what these tests are about
        raise export.NotPathReady

    monkeypatch.setattr(export, "ensure_career_path", no_paths)
    profile = await client.post("/api/profiles", json=PROFILE)
    assert profile.status_code == 201, profile.text
    resp = await client.post("/api/recommendations", json={"profile_id": profile.json()["id"]})
    assert resp.status_code == 201, resp.text
    yield resp.json()
    limiter.reset()


async def _pdf(client: AsyncClient, rec_id: str) -> PdfReader:
    resp = await client.get(f"/api/recommendations/{rec_id}/pdf")
    assert resp.status_code == 200, resp.text
    return PdfReader(io.BytesIO(resp.content))


def _text(reader: PdfReader) -> str:
    return re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in reader.pages))


@needs_weasyprint
async def test_pdf_has_routes_with_the_us_data_footer_and_no_job_sites(client, rec):
    text = _text(await _pdf(client, rec["id"]))
    assert "Based on US data (O*NET)" in text
    assert "Routes in" in text
    assert "linkedin.com" not in text.lower()
    for site in ("indeed", "glassdoor", "find openings"):
        assert site not in text.lower()


@needs_weasyprint
async def test_pdf_embeds_the_world_type_from_local_files(client, rec):
    reader = await _pdf(client, rec["id"])
    fonts: set[str] = set()
    for page in reader.pages:
        for font in (page["/Resources"].get("/Font") or {}).values():
            fonts.add(str(font.get_object()["/BaseFont"]))
    names = {re.sub(r"[\s-]", "", f) for f in fonts}
    assert any("EBGaramond" in f for f in names), fonts
    assert any("HankenGrotesk" in f for f in names), fonts


async def test_report_html_has_the_chart_and_no_coral(client, rec):
    results = ResultsV2.model_validate(rec["result"])
    html = export.render_report(results, routes_by_code={}, generated_at="7 December 2026")
    assert "<svg" in html
    assert "#ff8a70" not in html.lower() and "coral" not in html.lower()
    assert "linkedin" not in html.lower()


# ── The static chart: the same geometry as frontend/src/components/chart/geometry.ts ──


def test_chart_geometry_matches_the_screen():
    R = 200.0
    assert report_chart.plot_radius(0.0, R) == pytest.approx(0.08 * R)
    assert report_chart.plot_radius(1.0, R) == pytest.approx(R)
    # 0 degrees at 12 o'clock, clockwise; y grows down.
    x, y = report_chart.star_point(1.0, 0.0, R)
    assert (x, y) == pytest.approx((0.0, -R))
    x, y = report_chart.star_point(1.0, 90.0, R)
    assert (x, y) == pytest.approx((R, 0.0))
    x, y = report_chart.star_point(0.5, 180.0, R)
    assert x == pytest.approx(0.0, abs=1e-9) and y == pytest.approx(16 + (R - 16) * 0.5)
    # On a small chart the pole keeps 13 units clear, as on screen.
    assert report_chart.plot_radius(0.0, 100.0) == pytest.approx(13.0)


def _career(code, tier, ring, angle, fit, **kw):
    return {
        "code": code,
        "title": f"Title {code}",
        "family": FAMILIES[int(angle // 45) % 8],
        "tier": tier,
        "fit": fit,
        "ring": ring,
        "angle": angle,
        "dismissed": kw.get("dismissed", False),
        "reserve": kw.get("reserve"),
    }


def test_chart_labels_rings_families_and_every_drawn_star():
    careers = [
        _career("A", "strong", 0.0, 20.0, 0.8),
        _career("B", "stretch", 0.5, 120.0, 0.6),
        _career("C", "wildcard", 0.9, 250.0, 0.4),
        _career("D", "strong", 0.1, 300.0, 0.7, dismissed=True),
        _career("E", None, 0.4, 200.0, 0.5, reserve="stretch"),
    ]
    svg = report_chart.render_svg(careers, [("A", "B"), ("A", "D")])
    for ring in ("Strong fit", "Stretch", "Wildcard"):
        assert ring in svg
    for family in FAMILIES:  # set in tracked capitals, the paper's small-caps voice
        for word in family.replace(",", "").split():
            assert word.upper() in svg
    assert "You" in svg
    assert svg.count('class="star"') == 3
    for code in ("A", "B", "C"):
        assert f"Title {code}" in svg
    assert "Title D" not in svg and "Title E" not in svg
    # A constellation line only between drawn stars.
    assert svg.count('class="constellation"') == 1
    assert "#ff8a70" not in svg.lower()


async def test_report_leaves_out_courses_hosted_on_job_sites_and_prints_no_urls(client, rec):
    # A learning path can hold a LinkedIn Learning course; the report links no job site.
    results = ResultsV2.model_validate(rec["result"])
    career = next(c for c in results.careers if c.tier is not None and not c.dismissed)
    gap = career.evidence.gaps[0]

    def course(title, url, channel, minutes=None):
        return {
            "title": title,
            "url": url,
            "provider": "tavily",
            "channel": channel,
            "description": "d",
            "relevance_score": 0.5,
            "rationale": "r",
            "duration_minutes": minutes,
        }

    career.path = [
        PathStep.model_validate(
            {
                "gap": gap.model_dump(),
                "minutes": 70,
                "courses": [
                    course(
                        "Problem solving on LinkedIn",
                        "https://www.linkedin.com/learning/x",
                        "linkedin.com",
                    ),
                    course(
                        "A playlist", "https://www.youtube.com/playlist?list=abc", "Channel", 70
                    ),
                ],
            }
        )
    ]
    html = export.render_report(results, routes_by_code={}, generated_at="7 December 2026")
    assert "linkedin" not in html.lower()
    assert "A playlist" in html and "1 h 10 min" in html
    assert "youtube.com/playlist" not in html  # paper carries no raw URLs
