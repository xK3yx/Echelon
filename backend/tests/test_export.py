"""PDF export renders for real through WeasyPrint (no mocking)."""

import pathlib
import subprocess
import sys

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.recommendation import Recommendation
from app.routers import export

from .test_api import VALID_PROFILE

_BACKEND_DIR = pathlib.Path(__file__).resolve().parent.parent

_needs_weasyprint = pytest.mark.skipif(
    export._load_weasyprint() is None, reason="WeasyPrint system libraries not installed"
)

_CAREER = {
    "name": "Data Scientist",
    "slug": "data-scientist",
    "source": "manual",
    "category": "Data & Analytics",
    "confidence": 82.4,
    "fit_reasoning": "Strong Python and SQL background.",
    "strengths": ["Python", "SQL"],
    "risks": ["Limited statistics"],
    "rule_scores": {"skill": 0.3, "personality": 0.2, "interest": 0.1},
    "skill_gaps": [{"skill": "Statistics", "difficulty": "medium"}],
    "roadmap": [
        {"phase": "Beginner", "duration_weeks": 6, "skills": ["Statistics"], "projects": ["A", "B"]}
    ],
}


async def _make_recommendation(client: AsyncClient, db: AsyncSession) -> Recommendation:
    profile = (await client.post("/api/profiles", json=VALID_PROFILE)).json()
    rec = Recommendation(
        profile_id=profile["id"],
        result={"ranked_careers": [_CAREER], "proposed_careers": []},
        model_used="test-model",
    )
    db.add(rec)
    await db.commit()
    return rec


@_needs_weasyprint
async def test_export_pdf_renders(client: AsyncClient, db: AsyncSession):
    rec = await _make_recommendation(client, db)

    response = await client.get(f"/api/recommendations/{rec.id}/pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


async def test_export_pdf_503_when_weasyprint_unavailable(
    client: AsyncClient, db: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(export, "_load_weasyprint", lambda: None)
    rec = await _make_recommendation(client, db)

    response = await client.get(f"/api/recommendations/{rec.id}/pdf")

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
