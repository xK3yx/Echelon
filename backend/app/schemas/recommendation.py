from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class RecommendationRequest(BaseModel):
    profile_id: UUID
    refresh: bool = False


class RecommendationRead(BaseModel):
    id: UUID
    profile_id: UUID
    result: dict
    model_used: str
    is_public: bool = False
    share_id: str | None = None
    created_at: datetime

    # protected_namespaces=() silences the Pydantic v2 warning about
    # `model_used` colliding with the reserved "model_" namespace.
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class RecommendationPublic(BaseModel):
    """Read schema for public share pages. It carries nothing that unlocks an owner endpoint:
    no recommendation id, no profile_id."""

    result: dict
    model_used: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, protected_namespaces=())
