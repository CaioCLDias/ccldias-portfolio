from datetime import date

from pydantic import BaseModel, ConfigDict

from app.domain.content import ProjectKind
from app.domain.knowledge import KnowledgeKind
from app.domain.locale import Locale


class PublicModel(BaseModel):
    """Base for public output: frozen, and unknown attributes are never serialized."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ProfileOut(PublicModel):
    full_name: str
    headline: str
    summary: str
    about: str
    email: str
    avatar_url: str | None
    about_image_url: str | None = None
    github_url: str | None
    linkedin_url: str | None


class ExperienceOut(PublicModel):
    company: str
    title: str
    summary: str
    description: str
    start_date: date
    end_date: date | None
    current: bool
    technologies: list[str]


class ProjectOut(PublicModel):
    slug: str
    name: str
    kind: ProjectKind
    description: str
    details: str
    url: str | None
    repository_url: str | None
    image_url: str | None = None
    technologies: list[str]
    featured: bool


class EducationOut(PublicModel):
    institution: str
    title: str
    description: str
    start_date: date
    end_date: date | None


class CertificationOut(PublicModel):
    name: str
    issuer: str
    issued_on: date
    credential_url: str | None
    description: str


class SkillOut(PublicModel):
    name: str
    category: str


class ResumeOut(PublicModel):
    locale: Locale
    profile: ProfileOut
    experiences: list[ExperienceOut]
    projects: list[ProjectOut]
    education: list[EducationOut]
    certifications: list[CertificationOut]
    skills: list[SkillOut]


class CaseOut(PublicModel):
    """A published knowledge case. `place` is the company only when Caio linked the case to a
    role; otherwise the generic `setting` is all a visitor learns about where it happened."""

    slug: str
    kind: KnowledgeKind
    title: str
    setting: str
    place: str | None
    start_date: date
    end_date: date | None
    role: str
    context: str
    problem: str
    approach: str
    result: str
    lesson: str
    technologies: list[str]
    techniques: list[str]
