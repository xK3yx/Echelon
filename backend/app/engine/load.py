"""Load the committed O*NET snapshot into Postgres, once."""

import gzip
import json
import logging
from pathlib import Path

from sqlalchemy import func, insert, select

from app.models.onet import (
    CipProgram,
    OnetApprenticeship,
    OnetCip,
    OnetEducation,
    OnetElement,
    OnetMeta,
    OnetOccupation,
    OnetOccupationElement,
    OnetOccupationWorkStyle,
    OnetTech,
    OnetTitle,
    OnetTraining,
    OnetWorkStyle,
)

logger = logging.getLogger("echelon.engine.load")

CHUNK = 1000
ROUTES_MODELS = (OnetEducation, OnetTraining, CipProgram, OnetCip, OnetApprenticeship, OnetTitle)


async def _bulk_insert(session, model, rows: list[dict]) -> None:
    for i in range(0, len(rows), CHUNK):
        await session.execute(insert(model).values(rows[i : i + CHUNK]))


def _read_snapshot(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def _routes_rows(snap: dict) -> list[tuple]:
    """(model, rows) for each Phase 3 table, in insert order (programmes before links)."""
    return [
        (
            OnetEducation,
            [
                {"code": c, "category": cat, "share": share}
                for c, rows in snap.get("education", {}).items()
                for cat, share in rows
            ],
        ),
        (
            OnetTraining,
            [
                {"code": c, "scale": scale, "category": cat, "share": share}
                for c, scales in snap.get("training", {}).items()
                for scale, rows in scales.items()
                for cat, share in rows
            ],
        ),
        (
            CipProgram,
            [{"cip_code": cip, "title": title} for cip, title in snap.get("cip_programs", [])],
        ),
        (
            OnetCip,
            [
                {"code": c, "cip_code": cip}
                for c, cips in snap.get("cip_links", {}).items()
                for cip in cips
            ],
        ),
        (
            OnetApprenticeship,
            [
                {"code": c, "rapids_code": rc, "title": title, "term_hours": hours}
                for c, rows in snap.get("apprenticeships", {}).items()
                for rc, title, hours in rows
            ],
        ),
        (
            OnetTitle,
            [
                {"code": c, "title": t, "rank": i}
                for c, titles in snap.get("titles", {}).items()
                for i, t in enumerate(titles)
            ],
        ),
    ]


async def _routes_table_is_empty(session) -> bool:
    for model in ROUTES_MODELS:
        if await session.scalar(select(func.count()).select_from(model)) == 0:
            return True
    return False


async def _fill_routes_data(session, snap: dict) -> None:
    """Fill each Phase 3 table that is empty. Safe to repeat; never touches a filled table."""
    for model, rows in _routes_rows(snap):
        if rows and await session.scalar(select(func.count()).select_from(model)) == 0:
            await _bulk_insert(session, model, rows)


async def load_onet_if_empty(session_factory, path: Path) -> int:
    """Insert the snapshot unless `onet_meta` already has a row.

    Returns the number of occupations inserted (0 when already loaded).
    """
    async with session_factory() as session:
        loaded = await session.scalar(select(OnetMeta.release).limit(1))
        if loaded is not None:
            # A database loaded before Phase 3 has no routes data yet: fill what is empty.
            if await _routes_table_is_empty(session):
                await _fill_routes_data(session, _read_snapshot(Path(path)))
                await session.commit()
            logger.info("O*NET already loaded (release %s), skipping", loaded)
            return 0

        snap = _read_snapshot(Path(path))
        occupations = snap["occupations"]

        await _bulk_insert(
            session,
            OnetOccupation,
            [
                {
                    "code": o["code"],
                    "title": o["title"],
                    "description": o["description"],
                    "family": o["family"],
                    "job_zone": o["job_zone"],
                    "interests": o["interests"],
                    "tasks": o["tasks"],
                }
                for o in occupations
            ],
        )
        await _bulk_insert(session, OnetElement, snap["elements"])
        await _bulk_insert(session, OnetWorkStyle, snap["work_styles"])
        await _bulk_insert(
            session,
            OnetOccupationElement,
            [
                {"code": o["code"], "element_id": e["id"], "im": e["im"], "lv": e.get("lv")}
                for o in occupations
                for e in o["elements"]
            ],
        )
        await _bulk_insert(
            session,
            OnetOccupationWorkStyle,
            [
                {"code": o["code"], "style_id": w["id"], "im": w["im"]}
                for o in occupations
                for w in o["work_styles"]
            ],
        )
        await _bulk_insert(
            session,
            OnetTech,
            [
                {
                    "code": o["code"],
                    "example": t["example"],
                    "commodity": t["commodity"],
                    "hot": bool(t["hot"]),
                }
                for o in occupations
                for t in o["tech"]
            ],
        )
        await _fill_routes_data(session, snap)
        session.add(OnetMeta(release=str(snap["release"])))
        await session.commit()

    logger.info("loaded %d O*NET occupations (release %s)", len(occupations), snap["release"])
    return len(occupations)
