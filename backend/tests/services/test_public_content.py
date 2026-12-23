from dataclasses import replace

import pytest

from app.domain.content import EntityType
from app.domain.locale import Locale
from app.services.localization import ContentLocalizer
from app.services.public_content import (
    ContentReaders,
    ProfileNotFoundError,
    ProjectNotFoundError,
    PublicContentService,
)
from tests.fakes import factories
from tests.fakes.content import FakeContentReader, FakeProjectReader, FakeTranslationReader


@pytest.fixture
def translations() -> FakeTranslationReader:
    return FakeTranslationReader()


@pytest.fixture
def readers() -> ContentReaders:
    return ContentReaders(
        profiles=FakeContentReader([factories.profile()]),
        experiences=FakeContentReader([factories.experience()]),
        projects=FakeProjectReader([factories.project()]),
        education=FakeContentReader([factories.education()]),
        certifications=FakeContentReader([factories.certification()]),
        skills=FakeContentReader([factories.skill()]),
    )


@pytest.fixture
def service(readers: ContentReaders, translations: FakeTranslationReader) -> PublicContentService:
    return PublicContentService(readers, ContentLocalizer(translations))


def test_profile_combines_fixed_and_translated_fields(
    service: PublicContentService, translations: FakeTranslationReader
) -> None:
    translations.add(EntityType.PROFILE, 1, Locale.EN, headline="Backend engineer")

    profile = service.profile(Locale.EN)

    assert profile.full_name == "Caio Dias"
    assert profile.headline == "Backend engineer"


def test_profile_missing_raises_domain_error(
    readers: ContentReaders, translations: FakeTranslationReader
) -> None:
    empty = replace(readers, profiles=FakeContentReader())
    service = PublicContentService(empty, ContentLocalizer(translations))

    with pytest.raises(ProfileNotFoundError):
        service.profile(Locale.PT)


def test_experience_without_end_date_is_current(service: PublicContentService) -> None:
    [experience] = service.experiences(Locale.PT)

    assert experience.current is True
    assert experience.end_date is None


def test_project_by_slug_is_translated_with_fallback(
    service: PublicContentService, translations: FakeTranslationReader
) -> None:
    translations.add(EntityType.PROJECT, 1, Locale.PT, description="Chat", details="Detalhes")
    translations.add(EntityType.PROJECT, 1, Locale.EN, description="Chat app")

    project = service.project("olla-chat", Locale.EN)

    assert project.description == "Chat app"
    assert project.details == "Detalhes"


def test_unknown_project_slug_raises(service: PublicContentService) -> None:
    with pytest.raises(ProjectNotFoundError) as error:
        service.project("missing", Locale.PT)

    assert error.value.details == {"slug": "missing"}


def test_lists_preserve_repository_order(
    readers: ContentReaders, translations: FakeTranslationReader
) -> None:
    ordered = FakeProjectReader(
        [factories.project(id=2, slug="b"), factories.project(id=1, slug="a")]
    )
    readers_with_two = replace(readers, projects=ordered)
    service = PublicContentService(readers_with_two, ContentLocalizer(translations))

    assert [p.slug for p in service.projects(Locale.PT)] == ["b", "a"]


def test_resume_aggregates_every_section(
    service: PublicContentService, translations: FakeTranslationReader
) -> None:
    translations.add(EntityType.SKILL, 1, Locale.EN, category="Languages")

    resume = service.resume(Locale.EN)

    assert resume.locale is Locale.EN
    assert resume.profile.full_name == "Caio Dias"
    assert len(resume.experiences) == len(resume.projects) == 1
    assert len(resume.education) == len(resume.certifications) == 1
    assert resume.skills[0].category == "Languages"


def test_profile_exposes_the_about_image(translations: FakeTranslationReader) -> None:
    url = "https://cdn.example.test/images/about.webp"
    readers = ContentReaders(
        profiles=FakeContentReader([factories.profile(about_image_url=url)]),
        experiences=FakeContentReader([]),
        projects=FakeProjectReader([]),
        education=FakeContentReader([]),
        certifications=FakeContentReader([]),
        skills=FakeContentReader([]),
    )

    profile = PublicContentService(readers, ContentLocalizer(translations)).profile(Locale.EN)

    assert profile.about_image_url == url
