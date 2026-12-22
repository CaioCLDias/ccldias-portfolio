from datetime import date
from pathlib import Path

import pytest

from app.cli import DEFAULT_LEGACY_DIR, load_legacy_items
from app.domain.content import TRANSLATABLE_FIELDS, EntityType, ProjectKind
from app.models import Education, Experience, Profile, Project
from app.schemas.admin_content import (
    EducationFields,
    EntityFields,
    ExperienceFields,
    ProfileFields,
    ProjectFields,
)
from app.services.legacy_import import ProfileSeed, html_to_text, month_start, slugify
from app.services.seed import AlreadySeededError, SeedService, SeedTarget
from tests.fakes.admin import FakeTransaction
from tests.fakes.content import FakeContentStore, FakeTranslationStore

PROFILE = ProfileSeed("Caio Dias", "contact@example.com", "Engenheiro de Software")
SCHEMAS: dict[EntityType, type[EntityFields]] = {
    EntityType.PROFILE: ProfileFields,
    EntityType.EXPERIENCE: ExperienceFields,
    EntityType.PROJECT: ProjectFields,
    EntityType.EDUCATION: EducationFields,
}


@pytest.mark.parametrize(
    ("month", "year", "expected"),
    [("Dez", "2023", date(2023, 12, 1)), ("jul", "2017", date(2017, 7, 1)), ("Presente", "", None)],
)
def test_month_start(month: str, year: str, expected: date | None) -> None:
    assert month_start(month, year) == expected


def test_slugify_removes_accents() -> None:
    assert slugify("Jornada de Comunicação") == "jornada-de-comunicacao"


def test_html_to_text_keeps_paragraphs_and_drops_markup() -> None:
    markup = "<p>Ol&aacute;!</p><br><p>Linha 1<br>Linha 2<br><br>Fim <b>X</b></p>"

    assert html_to_text(markup) == "Olá!\n\nLinha 1\nLinha 2\n\nFim X"


def test_real_legacy_files_produce_valid_items() -> None:
    items = load_legacy_items(Path(DEFAULT_LEGACY_DIR), PROFILE)

    counts = {t: sum(1 for i in items if i.entity_type is t) for t in SCHEMAS}
    assert counts == {
        EntityType.PROFILE: 1,
        EntityType.EXPERIENCE: 6,
        EntityType.PROJECT: 10,
        EntityType.EDUCATION: 1,
    }
    for item in items:
        SCHEMAS[item.entity_type].model_validate(item.fields)  # same rules as the admin API
        assert set(item.texts) <= set(TRANSLATABLE_FIELDS[item.entity_type])
    about = next(i for i in items if i.entity_type is EntityType.PROFILE).texts["about"]
    assert "<" not in about
    current = next(i for i in items if i.entity_type is EntityType.EXPERIENCE)
    assert current.fields["end_date"] is None
    assert len({i.fields["slug"] for i in items if i.entity_type is EntityType.PROJECT}) == 10
    work = [i for i in items if i.fields.get("kind") is ProjectKind.WORK]
    assert work


def make_seeder() -> tuple[SeedService, dict[EntityType, SeedTarget], FakeTranslationStore]:
    targets = {
        EntityType.PROFILE: SeedTarget(FakeContentStore(), Profile),
        EntityType.EXPERIENCE: SeedTarget(FakeContentStore(), Experience),
        EntityType.PROJECT: SeedTarget(FakeContentStore(), Project),
        EntityType.EDUCATION: SeedTarget(FakeContentStore(), Education),
    }
    translations = FakeTranslationStore()
    return SeedService(targets, translations, FakeTransaction()), targets, translations


def test_seed_writes_portuguese_and_returns_translation_jobs() -> None:
    seeder, targets, translations = make_seeder()
    items = load_legacy_items(Path(DEFAULT_LEGACY_DIR), PROFILE)

    jobs = seeder.seed(items)

    assert len(targets[EntityType.PROJECT].store.list_all()) == 10
    assert all(t.locale == "pt" for t in translations.records)
    assert len(jobs) == len(items)


def test_seed_refuses_a_non_empty_database() -> None:
    seeder, _, _ = make_seeder()
    items = load_legacy_items(Path(DEFAULT_LEGACY_DIR), PROFILE)
    seeder.seed(items)

    with pytest.raises(AlreadySeededError):
        seeder.seed(items)
