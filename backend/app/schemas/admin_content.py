"""Admin input/output schemas. Fixed fields per entity; translatable text travels in `texts`."""

from collections.abc import Mapping
from datetime import date, datetime
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

from app.domain.content import ProjectKind, TranslationSource
from app.domain.knowledge import TECHNIQUE_PATTERN, KnowledgeKind
from app.domain.locale import Locale

WebUrl = Annotated[str, StringConstraints(pattern=r"^https?://\S+$", max_length=500)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Technology = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
SortOrder = Annotated[int, Field(ge=0, le=10_000)]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=80)]
TextValue = Annotated[str, StringConstraints(max_length=20_000)]


class EntityFields(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    @classmethod
    def validated(cls, data: Mapping[str, Any]) -> dict[str, Any]:
        """The fields after the same rules the admin API applies; raises ValidationError."""
        return cls.model_validate(data).model_dump()


class DateRangeFields(EntityFields):
    """Shared rule: a period cannot end before it starts. `end_date=None` means ongoing."""

    start_date: date
    end_date: date | None = None

    @model_validator(mode="after")
    def _end_not_before_start(self) -> Self:
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        return self


class ProfileFields(EntityFields):
    full_name: Name
    email: EmailStr
    avatar_url: WebUrl | None = None
    about_image_url: WebUrl | None = None
    github_url: WebUrl | None = None
    linkedin_url: WebUrl | None = None


class ExperienceFields(DateRangeFields):
    company: Name
    technologies: list[Technology] = Field(default_factory=list, max_length=30)
    sort_order: SortOrder = 0


class ProjectFields(EntityFields):
    slug: Slug
    name: Name
    kind: ProjectKind
    url: WebUrl | None = None
    repository_url: WebUrl | None = None
    image_url: WebUrl | None = None
    technologies: list[Technology] = Field(default_factory=list, max_length=30)
    featured: bool = False
    sort_order: SortOrder = 0


class EducationFields(DateRangeFields):
    institution: Name
    sort_order: SortOrder = 0


class CertificationFields(EntityFields):
    name: Name
    issuer: Name
    issued_on: date
    credential_url: WebUrl | None = None
    sort_order: SortOrder = 0


class SkillFields(EntityFields):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    sort_order: SortOrder = 0


class ContentIn[F: EntityFields](BaseModel):
    model_config = ConfigDict(extra="forbid")

    fields: F
    locale: Locale = Field(description="Language the `texts` are written in.")
    texts: dict[str, TextValue] = Field(default_factory=dict, max_length=10)


class TranslationOut(BaseModel):
    id: int
    locale: Locale
    field: str
    value: str
    source: TranslationSource
    reviewed: bool
    updated_at: datetime | None


class ContentOut[F: EntityFields](BaseModel):
    id: int
    fields: F
    translations: list[TranslationOut]


Technique = Annotated[str, StringConstraints(pattern=TECHNIQUE_PATTERN, max_length=50)]


class KnowledgeFields(DateRangeFields):
    """Publication status is not a field: it changes only through publish and unpublish."""

    slug: Slug
    kind: KnowledgeKind
    technologies: list[Technology] = Field(default_factory=list, max_length=30)
    techniques: list[Technique] = Field(default_factory=list, max_length=15)
    experience_id: int | None = Field(default=None, ge=1)
    sort_order: SortOrder = 0
