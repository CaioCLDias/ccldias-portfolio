"""Portfolio content for evals: the legacy seed (no database needed) or a live database."""

from collections.abc import Sequence
from datetime import date
from typing import Any

from app.cli import DEFAULT_LEGACY_DIR, load_legacy_items
from app.domain.content import EntityType
from app.domain.locale import Locale
from app.schemas.content import (
    EducationOut,
    ExperienceOut,
    ProfileOut,
    ProjectOut,
    ResumeOut,
)
from app.services.legacy_import import ProfileSeed, SeedItem

PROFILE = ProfileSeed(
    full_name="Caio Dias",
    email="contact@example.com",
    headline="Engenheiro de Software Backend",
    github_url="https://github.com/CaioCLDias",
    linkedin_url="https://www.linkedin.com/in/caio-cesar-lorenzon-dias/",
)


def seed_resume(locale: Locale) -> ResumeOut:
    """The seed is written in Portuguese, so both locales get the same texts."""
    items = load_legacy_items(DEFAULT_LEGACY_DIR, PROFILE)
    return ResumeOut(
        locale=locale,
        profile=[_profile(i) for i in _of(items, EntityType.PROFILE)][0],
        experiences=[_experience(i) for i in _of(items, EntityType.EXPERIENCE)],
        projects=[_project(i) for i in _of(items, EntityType.PROJECT)],
        education=[_education(i) for i in _of(items, EntityType.EDUCATION)],
        certifications=[],
        skills=[],
    )


def _of(items: Sequence[SeedItem], entity_type: EntityType) -> list[SeedItem]:
    return [item for item in items if item.entity_type is entity_type]


def _values(item: SeedItem, *texts: str) -> dict[str, Any]:
    fields = {k: v for k, v in item.fields.items() if k != "sort_order"}
    return fields | {name: item.texts.get(name, "") for name in texts}


def _profile(item: SeedItem) -> ProfileOut:
    return ProfileOut(**_values(item, "headline", "summary", "about"))


def _experience(item: SeedItem) -> ExperienceOut:
    end: date | None = item.fields["end_date"]
    return ExperienceOut(**_values(item, "title", "summary", "description"), current=end is None)


def _project(item: SeedItem) -> ProjectOut:
    return ProjectOut(**_values(item, "description", "details"))


def _education(item: SeedItem) -> EducationOut:
    return EducationOut(**_values(item, "title", "description"))
