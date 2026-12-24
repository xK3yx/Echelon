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
from app.engine.families import FAMILIES
from app.engine.openings import load_sites
from app.limiter import limiter
from app.routers import export
from app.schemas.engine import PathStep, ResultsV2
from app.services import report_chart
from tests.conftest import PROFILE

_BACKEND_DIR = pathlib.Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.usefixtures("basic_gaps")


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
async def rec(client: AsyncClient, db_with_fixture, monkeypatch) -> dict:
    limiter.reset()
    monkeypatch.setitem(engine_config.STRONG, "skills_min", 0.0)
    monkeypatch.setitem(engine_config.STRONG, "interest_min", 0.9)
    monkeypatch.setattr("app.budget.llm_or_none", lambda: None)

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


def _links(reader: PdfReader) -> list[str]:
    """Every link target in the PDF."""
    uris = []
    for page in reader.pages:
        for annot in page.get("/Annots") or []:
            action = annot.get_object().get("/A")
            if action is not None and "/URI" in action:
                uris.append(str(action["/URI"]))
    return uris


def _job_site_urls() -> list[str]:
    """Find openings' job-site links (job_sites.yaml) plus anything under linkedin.com/jobs."""
    urls = [site.url.rstrip("/") for site in load_sites()]
    return [*urls, "linkedin.com/jobs"]


@needs_weasyprint
async def test_pdf_has_routes_with_the_us_data_footer_and_no_job_sites(client, rec):
    reader = await _pdf(client, rec["id"])
    text = _text(reader)
    assert "Based on US data (O*NET)" in text
    assert "Routes in" in text
    assert "find openings" not in text.lower()
    # Course links are fine; Find openings' job-site links are not, in the text or as links.
    haystack = (text + " " + " ".join(_links(reader))).lower()
    for url in _job_site_urls():
        bare = url.lower().split("://")[-1].removeprefix("www.")
        assert bare not in haystack.replace("www.", ""), url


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
    for url in _job_site_urls():
        assert url.lower() not in html.lower(), url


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


def _course(title, url, channel, minutes=None):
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


def _with_path(rec) -> tuple[ResultsV2, str]:
    results = ResultsV2.model_validate(rec["result"])
    career = next(c for c in results.careers if c.tier is not None and not c.dismissed)
    career.path = [
        PathStep.model_validate(
            {
                "gap": career.evidence.gaps[0].model_dump(),
                "minutes": 70,
                "courses": [
                    _course(
                        "Problem solving on LinkedIn",
                        "https://www.linkedin.com/learning/x",
                        "linkedin.com",
                    ),
                    _course(
                        "A playlist", "https://www.youtube.com/playlist?list=abc", "Channel", 70
                    ),
                ],
            }
        )
    ]
    return results, career.code


async def test_report_keeps_a_linkedin_learning_course_and_prints_no_raw_urls(client, rec):
    # R27: only Find openings stays off paper. LinkedIn Learning is a course, not a job link.
    results, _ = _with_path(rec)
    html = export.render_report(results, routes_by_code={}, generated_at="7 December 2026")
    assert "Problem solving on LinkedIn" in html
    assert 'href="https://www.linkedin.com/learning/x"' in html
    assert "A playlist" in html and "1 h 10 min" in html
    assert ">https://" not in html  # the paper carries links, not printed URLs
    for url in _job_site_urls():
        assert url.lower() not in html.lower(), url


@needs_weasyprint
async def test_pdf_links_a_linkedin_learning_course(client, rec):
    results, _ = _with_path(rec)
    html = export.render_report(results, routes_by_code={}, generated_at="7 December 2026")
    wp = export._load_weasyprint()
    reader = PdfReader(io.BytesIO(wp.HTML(string=html).write_pdf()))
    assert "https://www.linkedin.com/learning/x" in _links(reader)
    assert "Problem solving on LinkedIn" in _text(reader)
    assert not any("linkedin.com/jobs" in u for u in _links(reader))


def test_the_report_date_has_no_leading_zero_and_needs_no_glibc():
    from datetime import UTC, datetime

    assert export._long_date(datetime(2026, 12, 7, tzinfo=UTC)) == "7 December 2026"
    assert export._long_date(datetime(2026, 1, 21, tzinfo=UTC)) == "21 January 2026"


def test_the_pdf_rounds_a_share_half_up_like_the_screen():
    assert export._share(12.5) == "13%"
    assert export._share(0.5) == "under 1%"
    assert export._share(1.5) == "2%"
    assert export._share(2.5) == "3%"
    assert export._share(84.8) == "85%"
