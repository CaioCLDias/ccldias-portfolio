from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.core.errors import ConflictError
from app.domain.content import EntityType, TranslationSource
from app.domain.locale import DEFAULT_LOCALE, Locale
from app.repositories.content import ContentStore
from app.repositories.translations import TranslationStore
from app.services.legacy_import import SeedItem
from app.services.ports import Transaction
from app.services.translation_jobs import TranslationJob


class AlreadySeededError(ConflictError):
    code = "already_seeded"
    default_message = "The database already has content; seeding only runs on an empty database."


@dataclass(frozen=True, slots=True)
class SeedTarget:
    store: ContentStore[Any]
    factory: Callable[..., Any]


class SeedService:
    """Writes seed items in one transaction and returns the translation jobs they need."""

    def __init__(
        self,
        targets: Mapping[EntityType, SeedTarget],
        translations: TranslationStore,
        transaction: Transaction,
    ) -> None:
        self._targets = targets
        self._translations = translations
        self._transaction = transaction

    def seed(
        self, items: Sequence[SeedItem], locale: Locale = DEFAULT_LOCALE
    ) -> list[TranslationJob]:
        if any(target.store.list_all() for target in self._targets.values()):
            raise AlreadySeededError()
        jobs: list[TranslationJob] = []
        for item in items:
            target = self._targets[item.entity_type]
            entity = target.factory(**item.fields)
            target.store.add(entity)
            self._translations.upsert(
                item.entity_type, entity.id, locale, item.texts, TranslationSource.HUMAN
            )
            if item.texts:
                jobs.append(TranslationJob(item.entity_type, entity.id, locale, tuple(item.texts)))
        self._transaction.commit()
        return jobs
