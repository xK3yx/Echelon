"""Find openings: a curated, link-checked list of job sites per career family.

Links only. Nothing about the person is sent anywhere: the search links carry a job title from
O*NET's Sample of Reported Titles, never anything from the profile.
"""

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote

import yaml
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.families import FAMILIES
from app.models.onet import OnetTitle
from app.schemas.openings import Openings, OpeningSite

SITES_PATH = Path(__file__).resolve().parents[2] / "data" / "job_sites.yaml"
SCOPE_ORDER = {"international": 0, "remote": 1, "regional": 2}
TITLE_COUNT = 3


class Site(BaseModel):
    name: str
    url: str
    search_url_template: str | None = None
    scope: Literal["international", "remote", "regional"]
    general: bool = False
    families: list[str]
    checked: date

    @field_validator("search_url_template")
    @classmethod
    def _template_has_a_slot(cls, v: str | None) -> str | None:
        if v is not None and "{q}" not in v:
            raise ValueError('search_url_template must contain "{q}"')
        return v

    @field_validator("families")
    @classmethod
    def _known_families(cls, v: list[str]) -> list[str]:
        if v != ["*"]:
            unknown = set(v) - set(FAMILIES)
            if unknown or not v:
                raise ValueError(f"unknown or empty families: {sorted(unknown)}")
        return v


class SiteList(BaseModel):
    sites: list[Site]


@lru_cache(maxsize=1)
def load_sites() -> tuple[Site, ...]:
    raw = yaml.safe_load(SITES_PATH.read_text(encoding="utf-8"))
    return tuple(SiteList.model_validate(raw).sites)


_cache: dict[str, Openings] = {}


def reset_cache() -> None:
    _cache.clear()
    load_sites.cache_clear()


async def openings_for(code: str, family: str, db: AsyncSession) -> Openings:
    """Job sites for a career: its family's sites plus the general ones. The non-general sites
    come first (international, then remote, then regional), then the big general boards.
    `search_url` is the site's template with the first reported title URL-encoded, or None where the
    site has no stable search URL."""
    if code in _cache:
        return _cache[code]
    titles = list(
        (
            await db.scalars(
                select(OnetTitle.title)
                .where(OnetTitle.code == code)
                .order_by(OnetTitle.rank)
                .limit(TITLE_COUNT)
            )
        ).all()
    )
    chosen = [s for s in load_sites() if "*" in s.families or family in s.families]
    # The big general boards go last; the rest by scope. Stable, so file order within a group.
    chosen.sort(key=lambda s: (s.general, SCOPE_ORDER[s.scope] if not s.general else 0))
    sites = [
        OpeningSite(
            name=s.name,
            url=s.url,
            search_url=(
                s.search_url_template.replace("{q}", quote(titles[0], safe=""))
                if s.search_url_template and titles
                else None
            ),
            scope=s.scope,
            general=s.general,
        )
        for s in chosen
    ]
    result = Openings(titles=titles, sites=sites)
    _cache[code] = result
    return result
