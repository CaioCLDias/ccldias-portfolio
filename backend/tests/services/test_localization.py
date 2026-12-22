from app.domain.content import EntityType
from app.domain.locale import Locale
from app.services.localization import ContentLocalizer
from tests.fakes.content import FakeTranslationReader

PROJECT = EntityType.PROJECT


def make_localizer() -> tuple[ContentLocalizer, FakeTranslationReader]:
    reader = FakeTranslationReader()
    return ContentLocalizer(reader), reader


def test_returns_requested_locale_when_present() -> None:
    localizer, reader = make_localizer()
    reader.add(PROJECT, 1, Locale.PT, description="Plataforma de chat")
    reader.add(PROJECT, 1, Locale.EN, description="Chat platform")

    texts = localizer.texts_of(PROJECT, 1, Locale.EN)

    assert texts["description"] == "Chat platform"


def test_falls_back_to_portuguese_per_field() -> None:
    localizer, reader = make_localizer()
    reader.add(PROJECT, 1, Locale.PT, description="Plataforma", details="Detalhes")
    reader.add(PROJECT, 1, Locale.EN, description="Platform")

    texts = localizer.texts_of(PROJECT, 1, Locale.EN)

    assert texts["description"] == "Platform"
    assert texts["details"] == "Detalhes"


def test_portuguese_never_falls_back_to_english() -> None:
    localizer, reader = make_localizer()
    reader.add(PROJECT, 1, Locale.EN, description="Platform")

    texts = localizer.texts_of(PROJECT, 1, Locale.PT)

    assert texts["description"] == ""


def test_missing_entity_and_field_read_as_empty() -> None:
    localizer, _ = make_localizer()

    texts = localizer.texts_for(PROJECT, [7], Locale.EN)

    assert texts[7]["anything"] == ""


def test_does_not_mix_entity_types() -> None:
    localizer, reader = make_localizer()
    reader.add(EntityType.SKILL, 1, Locale.PT, category="Backend")

    assert localizer.texts_of(PROJECT, 1, Locale.PT)["category"] == ""


def test_counterpart_locale() -> None:
    assert Locale.PT.counterpart is Locale.EN
    assert Locale.EN.counterpart is Locale.PT
