"""Education, training, CIP, apprenticeship and job-title data (Phase 3, task 1)."""

import gzip
import json
import sys
import zipfile
from pathlib import Path

from sqlalchemy import func, select

from app.engine.load import ROUTES_MODELS, load_onet_if_empty
from app.models.onet import (
    CipProgram,
    OnetApprenticeship,
    OnetCip,
    OnetEducation,
    OnetTitle,
    OnetTraining,
)

BACKEND = Path(__file__).resolve().parents[2]
FIXTURE = BACKEND / "tests" / "fixtures" / "onet_small.json.gz"
FULL = BACKEND / "data" / "onet" / "onet_snapshot.json.gz"
PREVIOUS_SNAPSHOT_BYTES = 837_767
BUDGET_BYTES = PREVIOUS_SNAPSHOT_BYTES + 1_048_576

sys.path.insert(0, str(BACKEND / "scripts"))
import build_onet_snapshot as builder  # noqa: E402


async def test_electricians_have_apprenticeship_rows_without_invented_hours(session_factory):
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as s:
        rows = (
            (
                await s.execute(
                    select(OnetApprenticeship).where(OnetApprenticeship.code == "47-2111.00")
                )
            )
            .scalars()
            .all()
        )
    assert rows and all(r.title and r.rapids_code for r in rows)
    # The official RAPIDS crosswalk carries no hours. Drop this once hours are sourced.
    assert all(r.term_hours is None for r in rows)


async def test_data_scientists_link_to_data_science_or_statistics_programmes(session_factory):
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as s:
        titles = (
            (
                await s.execute(
                    select(CipProgram.title)
                    .join(OnetCip, OnetCip.cip_code == CipProgram.cip_code)
                    .where(OnetCip.code == "15-2051.00")
                )
            )
            .scalars()
            .all()
        )
    assert any("Data Science" in t or "Statistics" in t for t in titles)


async def test_required_education_shares_sum_to_100(session_factory):
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as s:
        sums = (
            await s.execute(
                select(OnetEducation.code, func.sum(OnetEducation.share)).group_by(
                    OnetEducation.code
                )
            )
        ).all()
        cats = set((await s.execute(select(OnetEducation.category))).scalars().all())
    assert len(sums) >= 15
    assert all(abs(total - 100) <= 1 for _, total in sums)
    assert cats <= set(range(1, 13))


async def test_training_scales_and_categories(session_factory):
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as s:
        scales = set((await s.execute(select(OnetTraining.scale))).scalars().all())
    assert scales == {"RW", "PT", "OJ"}


async def test_electrician_titles_include_electrician(session_factory):
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as s:
        titles = (
            (
                await s.execute(
                    select(OnetTitle.title)
                    .where(OnetTitle.code == "47-2111.00")
                    .order_by(OnetTitle.rank)
                )
            )
            .scalars()
            .all()
        )
    assert "Electrician" in titles


async def test_new_tables_are_filled_for_a_database_that_already_has_phase_2_data(
    session_factory,
):
    await load_onet_if_empty(session_factory, FIXTURE)
    async with session_factory() as s:
        for model in ROUTES_MODELS:
            await s.execute(model.__table__.delete())
        await s.commit()
    assert await load_onet_if_empty(session_factory, FIXTURE) == 0  # nothing re-inserted
    async with session_factory() as s:
        for model in ROUTES_MODELS:
            assert await s.scalar(select(func.count()).select_from(model)) > 0


def test_snapshot_sections_and_size_budget():
    for path in (FIXTURE, FULL):
        snap = json.load(gzip.open(path))
        for key in ("education", "training", "cip_programs", "cip_links"):
            assert snap[key], (path.name, key)
        for key in ("apprenticeships", "titles"):
            assert snap[key], (path.name, key)
    assert FULL.stat().st_size < BUDGET_BYTES


def test_xlsx_reader_reads_shared_strings_and_numbers(tmp_path):
    sheet = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>7</v></c></row>'
        '<row r="2"><c r="A2" t="s"><v>1</v></c><c r="C2" t="s"><v>0</v></c></row>'
        "</sheetData></worksheet>"
    )
    strings = (
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<si><t>x</t></si><si><r><t>y</t></r><r><t>z</t></r></si></sst>"
    )
    path = tmp_path / "t.xlsx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)
        z.writestr("xl/sharedStrings.xml", strings)
    assert builder.read_xlsx(path) == [["x", "7"], ["yz", "", "x"]]


def test_migration_0012_is_chained_after_0011():
    text = (BACKEND / "alembic" / "versions" / "0012_routes_data.py").read_text()
    assert 'revision: str = "0012"' in text and '"0011"' in text
