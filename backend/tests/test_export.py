"""PDF export plumbing that needs no O*NET data: the 503 path and lazy WeasyPrint import."""

import pathlib
import subprocess
import sys
import uuid

import pytest
from httpx import AsyncClient

from app.routers import export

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
