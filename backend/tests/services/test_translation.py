from collections.abc import Mapping

import pytest

from app.domain.content import EntityType, TranslationSource
from app.domain.locale import Locale
from app.services.translation import DisabledTranslator, TranslationFailedError, TranslationService
from app.services.translation_jobs import TranslationJob
from tests.fakes.admin import FakeTransaction
from tests.fakes.content import FakeTranslationStore

PROJECT = EntityType.PROJECT


class UppercaseTranslator:
    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []

    def translate(self, texts: Mapping[str, str], source: Locale, target: Locale) -> dict[str, str]:
        self.calls.append(dict(texts))
        return {k: v.upper() for k, v in texts.items()}


class FailingTranslator:
    def translate(self, texts: Mapping[str, str], source: Locale, target: Locale) -> dict[str, str]:
        raise TranslationFailedError()


def job(*fields: str) -> TranslationJob:
    return TranslationJob(PROJECT, 1, Locale.PT, fields)


@pytest.fixture
def store() -> FakeTranslationStore:
    s = FakeTranslationStore()
    s.upsert(
        PROJECT, 1, Locale.PT, {"description": "chat", "details": "mais"}, TranslationSource.HUMAN
    )
    return s


def test_translates_into_counterpart_as_unreviewed_machine_text(
    store: FakeTranslationStore,
) -> None:
    tx = FakeTransaction()
    TranslationService(store, UppercaseTranslator(), tx).run(job("description", "details"))

    record = store.value(1, Locale.EN, "description")
    assert record is not None
    assert record.value == "CHAT"
    assert record.source is TranslationSource.MACHINE and not record.reviewed
    assert tx.commits == 1


def test_only_requested_fields_are_translated(store: FakeTranslationStore) -> None:
    translator = UppercaseTranslator()
    TranslationService(store, translator, FakeTransaction()).run(job("details"))

    assert translator.calls == [{"details": "mais"}]


def test_never_overwrites_human_translation(store: FakeTranslationStore) -> None:
    store.upsert(PROJECT, 1, Locale.EN, {"description": "Chat app"}, TranslationSource.HUMAN)
    translator = UppercaseTranslator()

    TranslationService(store, translator, FakeTransaction()).run(job("description", "details"))

    assert translator.calls == [{"details": "mais"}]
    record = store.value(1, Locale.EN, "description")
    assert record is not None and record.value == "Chat app"


def test_nothing_pending_makes_no_call(store: FakeTranslationStore) -> None:
    translator = UppercaseTranslator()
    tx = FakeTransaction()

    TranslationService(store, translator, tx).run(job("missing"))

    assert translator.calls == [] and tx.commits == 0


@pytest.mark.parametrize("translator", [FailingTranslator(), DisabledTranslator()])
def test_provider_failure_is_swallowed(store: FakeTranslationStore, translator: object) -> None:
    tx = FakeTransaction()

    TranslationService(store, translator, tx).run(job("description"))  # type: ignore[arg-type]

    assert store.value(1, Locale.EN, "description") is None
    assert tx.commits == 0


def test_an_empty_human_text_is_translated(store: FakeTranslationStore) -> None:
    store.upsert(PROJECT, 1, Locale.EN, {"description": ""}, TranslationSource.HUMAN)
    translator = UppercaseTranslator()

    TranslationService(store, translator, FakeTransaction()).run(job("description"))

    record = store.value(1, Locale.EN, "description")
    assert record is not None and record.value and record.source is TranslationSource.MACHINE
