"""Find openings: links to job sites where people run their own search."""

from typing import Literal

from pydantic import BaseModel


class OpeningSite(BaseModel):
    name: str
    url: str
    search_url: str | None = None
    scope: Literal["international", "remote", "regional"]
    general: bool = False


class Openings(BaseModel):
    titles: list[str]
    sites: list[OpeningSite]
