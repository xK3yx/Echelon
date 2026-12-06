"""Load the committed O*NET snapshot into Postgres, once."""

import gzip
import json
import logging
from pathlib import Path

from sqlalchemy import insert, select

from app.models.onet import (
    OnetElement,
    OnetMeta,
    OnetOccupation,
    OnetOccupationElement,
    OnetOccupationWorkStyle,
    OnetTech,
    OnetWorkStyle,
)

logger = logging.getLogger("echelon.engine.load")

CHUNK = 1000


async def _bulk_insert(session, model, rows: list[dict]) -> None:
    for i in range(0, len(rows), CHUNK):
        await session.execute(insert(model).values(rows[i : i + CHUNK]))


def _read_snapshot(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


async def load_onet_if_empty(session_factory, path: Path) -> int:
    """Insert the snapshot unless `onet_meta` already has a row.

    Returns the number of occupations inserted (0 when already loaded).
    """
    async with session_factory() as session:
        loaded = await session.scalar(select(OnetMeta.release).limit(1))
        if loaded is not None:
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
        session.add(OnetMeta(release=str(snap["release"])))
        await session.commit()

    logger.info("loaded %d O*NET occupations (release %s)", len(occupations), snap["release"])
    return len(occupations)
