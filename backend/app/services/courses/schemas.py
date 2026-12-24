"""
Shared schemas for the course recommendation pipeline.

Course dicts are stored as-is in the CourseCache JSONB column, so every
field must be JSON-serialisable.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Course(BaseModel):
    title: str
    url: str
    provider: str  # "youtube" or "tavily" (Phase 5b)
    thumbnail: str | None = None
    channel: str
    description: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    rationale: str
    # Real playlist/video length from the provider; None when unknown.
    duration_minutes: int | None = None

    def to_dict(self) -> dict:
        return self.model_dump()
