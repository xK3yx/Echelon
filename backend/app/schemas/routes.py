"""Routes in: how people usually get into a career, from O*NET data."""

from pydantic import BaseModel


class Level(BaseModel):
    bucket: str
    share: float  # percent of workers, from O*NET


class Specialisation(BaseModel):
    series_title: str
    programs: list[str]


class LadderStep(BaseModel):
    step: str
    # Fields of study (CIP titles). Either a flat list or, when the programmes span more than
    # one 4-digit CIP series, `specialisations`; never both. `more_fields` is the rest.
    fields: list[str] | None = None
    specialisations: list[Specialisation] | None = None
    more_fields: list[str] = []
    note: str | None = None


class Apprenticeship(BaseModel):
    titles: list[str]
    # Programme term in years at 2,000 hours a year. None when no linked programme has hours.
    years_min: float | None = None
    years_max: float | None = None


class Training(BaseModel):
    on_the_job: str | None = None
    on_site: str | None = None
    experience: str | None = None


class Routes(BaseModel):
    levels: list[Level]
    # Every bucket with a share above 0, in level order (for the expanded view).
    distribution: list[Level]
    ladder: list[LadderStep]
    apprenticeship: Apprenticeship | None = None
    training: Training
    licence_note: bool
    source_note: str
    empty: bool
    # Fields of study for a career with no education-level data (`empty`) that still has CIP
    # links: the same shape as a ladder step's. Always None / [] when the career has RL data.
    fields: list[str] | None = None
    specialisations: list[Specialisation] | None = None
    more_fields: list[str] = []
