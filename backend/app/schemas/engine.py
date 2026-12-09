from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.profile import EducationLevel
from app.services.courses.schemas import Course

Area = Literal["R", "I", "A", "S", "E", "C"]


class ProfileV2(BaseModel):
    skills: list[str] = Field(default_factory=list, max_length=60)
    interest_answers: dict[str, int] | None = None
    riasec_direct: dict[Area, int] | None = None
    work_styles: dict[str, int]
    education_level: EducationLevel

    @field_validator("skills")
    @classmethod
    def _clean_skills(cls, skills: list[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for raw in skills:
            skill = raw.strip()
            if not 1 <= len(skill) <= 80:
                raise ValueError("each skill must be 1-80 characters")
            if skill.lower() not in seen:
                seen.add(skill.lower())
                out.append(skill)
        return out

    @field_validator("interest_answers")
    @classmethod
    def _check_answers(cls, answers: dict[str, int] | None) -> dict[str, int] | None:
        if answers is not None and any(v not in (0, 1, 2) for v in answers.values()):
            raise ValueError("interest answers must be 0, 1 or 2")
        return answers

    @field_validator("riasec_direct")
    @classmethod
    def _check_direct(cls, direct: dict[str, int] | None) -> dict[str, int] | None:
        if direct is None:
            return direct
        if set(direct) != set(Area.__args__):
            raise ValueError("riasec_direct must give all six areas")
        if any(not 1 <= v <= 7 for v in direct.values()):
            raise ValueError("riasec_direct values must be 1-7")
        return direct

    @field_validator("work_styles")
    @classmethod
    def _check_styles(cls, styles: dict[str, int]) -> dict[str, int]:
        if any(not 1 <= v <= 5 for v in styles.values()):
            raise ValueError("work style values must be 1-5")
        return styles

    @model_validator(mode="after")
    def _exactly_one_interest_source(self) -> "ProfileV2":
        if (self.interest_answers is None) == (self.riasec_direct is None):
            raise ValueError("provide exactly one of interest_answers and riasec_direct")
        return self


class ProfileV2Read(BaseModel):
    id: UUID
    skills: list[str]
    riasec: dict[str, float]
    interest_answers: dict[str, int] | None
    work_styles: dict[str, int]
    education_level: EducationLevel
    created_at: datetime

    model_config = {"from_attributes": True}


class WorkStyleRead(BaseModel):
    id: str
    name: str


class QuestionnaireRead(BaseModel):
    source: str
    items: list[dict]
    work_styles: list[WorkStyleRead]


class SkillMatch(BaseModel):
    user_skill: str
    element_id: str
    element_name: str
    importance: float


class Gap(BaseModel):
    element_id: str
    element_name: str
    kind: str  # O*NET element kind: "skill" or "knowledge"
    importance: float
    level_required: float | None  # O*NET leaves the level null for a few elements


class Evidence(BaseModel):
    transferable: list[SkillMatch]
    interest_codes: list[str]
    styles_aligned: list[str]
    gaps: list[Gap]
    job_zone: int
    job_zone_label: str
    unmatched_skills: list[str]


class PathStep(BaseModel):
    gap: Gap
    courses: list[Course]
    minutes: int | None


class ComponentsRead(BaseModel):
    interest: float
    skills: float
    work_style: float


class RoutesReason(BaseModel):
    needed_bucket: str  # a phrase with its article, e.g. "a bachelor's degree"
    your_level: str  # the profile's education, in plain words


class CareerResult(BaseModel):
    code: str
    title: str
    family: str
    tier: Literal["strong", "stretch", "wildcard"] | None
    fit: float
    components: ComponentsRead
    confidence: float
    ring: float
    angle: float
    evidence: Evidence
    explanation: str
    explanation_source: Literal["llm", "template"]
    dismissed: bool
    # Set on a career that passed a tier's rules but was cut by its cap (tier is then None).
    # "stretch" also holds Strong's overflow. Absent from results stored before this field.
    reserve: Literal["stretch", "wildcard"] | None = None
    # "skills" when the career is in Stretch for its skills fit, not the interest rules.
    # Absent from results stored before this field.
    entry: Literal["interest", "skills"] = "interest"
    # Why a skills-led career is shown: "flat_interests" when the profile's interests said nothing.
    # Absent from results stored before this field.
    entry_reason: Literal["skills", "flat_interests"] | None = None
    # Built on demand by the path endpoint, then stored; None until it is requested.
    path: list[PathStep] | None = None
    # True when the career passes every Strong rule except the education gate; its Routes
    # section opens by default. Absent from results stored before these fields.
    routes_open: bool = False
    routes_reason: RoutesReason | None = None


class NormalisedSkillRead(BaseModel):
    raw: str
    element_ids: list[str]
    tech_examples: list[str]
    matched: bool
    # The AI matcher gave nothing usable, so this skill's match is unknown, not "none".
    degraded: bool = False
    # Degraded because its answer was not believed (False: the call itself failed).
    unsure: bool = False


class ReserveEntry(BaseModel):
    """A career in a reserve with no card of its own: enough to list and search it."""

    code: str
    title: str
    family: str
    reserve: Literal["stretch", "wildcard"]
    entry: Literal["interest", "skills"] = "interest"
    entry_reason: Literal["skills", "flat_interests"] | None = None


class ResultsV2(BaseModel):
    version: Literal[2] = 2
    release: str
    careers: list[CareerResult]
    constellations: list[tuple[str, str]]
    unmatched_skills: list[str]
    # How the profile's skills were mapped onto O*NET at create time. Steering replays
    # over these, so the same steering always gives the same evidence.
    normalised_skills: list[NormalisedSkillRead]
    # Why the results are broad (few skills, flat interests). The default keeps results
    # stored before this field existed valid.
    profile_hints: list[Literal["few_skills", "flat_interests"]] = []
    # Some skills could not be matched because the AI matcher failed; they are left out of
    # `unmatched_skills` (which means "not in O*NET"). Re-running later may match them.
    normalisation_degraded: bool = False
    # Reserve careers beyond the first MORE_LIMIT of each reserve. Their cards are built on
    # demand by the career endpoint. The default keeps older stored results valid.
    reserve_index: list[ReserveEntry] = []


class SteerAction(BaseModel):
    code: str
    action: Literal["more", "less", "restore"]
    at: datetime


class SteerRequest(BaseModel):
    code: str
    action: Literal["more", "less", "restore"]


class OccupationRead(BaseModel):
    code: str
    title: str
    family: str
    description: str
    tasks: list[str]
    job_zone: int
    job_zone_label: str
