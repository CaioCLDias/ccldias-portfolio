"""Admin schemas for publishing knowledge entries and editing the deny list.

Nothing here is served by a public endpoint: findings and deny terms are for the admin only.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.domain.knowledge import FindingReason, KnowledgeStatus
from app.domain.locale import Locale


class FindingOut(BaseModel):
    field: str
    reason: FindingReason
    locale: Locale | None
    match: str | None


class PublicationReviewOut(BaseModel):
    entry_id: int
    status: KnowledgeStatus
    visible: bool
    findings: list[FindingOut]


class DenyTermIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    match_case: bool = False
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None


class DenyTermOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    term: str
    match_case: bool
    note: str | None
