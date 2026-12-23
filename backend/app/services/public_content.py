from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.core.errors import NotFoundError
from app.domain.content import EntityType
from app.domain.locale import Locale
from app.models import Certification, Education, Experience, Profile, Project, Skill
from app.repositories.content import ContentReader, ProjectReader
from app.schemas.content import (
    CertificationOut,
    EducationOut,
    ExperienceOut,
    ProfileOut,
    ProjectOut,
    ResumeOut,
    SkillOut,
)
from app.services.localization import ContentLocalizer, LocalizedTexts


class ProfileNotFoundError(NotFoundError):
    code = "profile_not_found"
    default_message = "The profile has not been created yet."


class ProjectNotFoundError(NotFoundError):
    code = "project_not_found"
    default_message = "Project not found."


class _HasId(Protocol):
    @property
    def id(self) -> int: ...


@dataclass(frozen=True, slots=True)
class ContentReaders:
    profiles: ContentReader[Profile]
    experiences: ContentReader[Experience]
    projects: ProjectReader
    education: ContentReader[Education]
    certifications: ContentReader[Certification]
    skills: ContentReader[Skill]


class PublicContentService:
    """Read side of the portfolio: every entity already resolved into one locale."""

    def __init__(self, readers: ContentReaders, localizer: ContentLocalizer) -> None:
        self._readers = readers
        self._localizer = localizer

    def profile(self, locale: Locale) -> ProfileOut:
        profiles = self._readers.profiles.list_all()
        if not profiles:
            raise ProfileNotFoundError()
        return self._localize(EntityType.PROFILE, profiles[:1], locale, _profile_out)[0]

    def experiences(self, locale: Locale) -> list[ExperienceOut]:
        items = self._readers.experiences.list_all()
        return self._localize(EntityType.EXPERIENCE, items, locale, _experience_out)

    def projects(self, locale: Locale) -> list[ProjectOut]:
        items = self._readers.projects.list_all()
        return self._localize(EntityType.PROJECT, items, locale, _project_out)

    def project(self, slug: str, locale: Locale) -> ProjectOut:
        project = self._readers.projects.get_by_slug(slug)
        if project is None:
            raise ProjectNotFoundError(details={"slug": slug})
        return self._localize(EntityType.PROJECT, [project], locale, _project_out)[0]

    def education(self, locale: Locale) -> list[EducationOut]:
        items = self._readers.education.list_all()
        return self._localize(EntityType.EDUCATION, items, locale, _education_out)

    def certifications(self, locale: Locale) -> list[CertificationOut]:
        items = self._readers.certifications.list_all()
        return self._localize(EntityType.CERTIFICATION, items, locale, _certification_out)

    def skills(self, locale: Locale) -> list[SkillOut]:
        items = self._readers.skills.list_all()
        return self._localize(EntityType.SKILL, items, locale, _skill_out)

    def resume(self, locale: Locale) -> ResumeOut:
        return ResumeOut(
            locale=locale,
            profile=self.profile(locale),
            experiences=self.experiences(locale),
            projects=self.projects(locale),
            education=self.education(locale),
            certifications=self.certifications(locale),
            skills=self.skills(locale),
        )

    def _localize[E: _HasId, O](
        self,
        entity_type: EntityType,
        entities: Sequence[E],
        locale: Locale,
        build: Callable[[E, LocalizedTexts], O],
    ) -> list[O]:
        texts = self._localizer.texts_for(entity_type, [e.id for e in entities], locale)
        return [build(entity, texts[entity.id]) for entity in entities]


def _profile_out(p: Profile, t: LocalizedTexts) -> ProfileOut:
    return ProfileOut(
        full_name=p.full_name,
        headline=t["headline"],
        summary=t["summary"],
        about=t["about"],
        email=p.email,
        avatar_url=p.avatar_url,
        about_image_url=p.about_image_url,
        github_url=p.github_url,
        linkedin_url=p.linkedin_url,
    )


def _experience_out(e: Experience, t: LocalizedTexts) -> ExperienceOut:
    return ExperienceOut(
        company=e.company,
        title=t["title"],
        summary=t["summary"],
        description=t["description"],
        start_date=e.start_date,
        end_date=e.end_date,
        current=e.end_date is None,
        technologies=list(e.technologies),
    )


def _project_out(p: Project, t: LocalizedTexts) -> ProjectOut:
    return ProjectOut(
        slug=p.slug,
        name=p.name,
        kind=p.kind,
        description=t["description"],
        details=t["details"],
        url=p.url,
        repository_url=p.repository_url,
        image_url=p.image_url,
        technologies=list(p.technologies),
        featured=p.featured,
    )


def _education_out(e: Education, t: LocalizedTexts) -> EducationOut:
    return EducationOut(
        institution=e.institution,
        title=t["title"],
        description=t["description"],
        start_date=e.start_date,
        end_date=e.end_date,
    )


def _certification_out(c: Certification, t: LocalizedTexts) -> CertificationOut:
    return CertificationOut(
        name=c.name,
        issuer=c.issuer,
        issued_on=c.issued_on,
        credential_url=c.credential_url,
        description=t["description"],
    )


def _skill_out(s: Skill, t: LocalizedTexts) -> SkillOut:
    return SkillOut(name=s.name, category=t["category"])
