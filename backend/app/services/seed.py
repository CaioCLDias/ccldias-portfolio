from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.core.errors import BusinessRuleViolationError, ConflictError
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


class InvalidSeedDataError(BusinessRuleViolationError):
    code = "invalid_seed_data"
    default_message = "The seed data does not pass the content rules; nothing was written."


FieldsValidator = Callable[[Mapping[str, Any]], dict[str, Any]]
"""Checks an entity's fields against the content rules and returns them normalised. Raises
``ValueError`` (pydantic's ``ValidationError`` is one) when they are invalid."""


@dataclass(frozen=True, slots=True)
class SeedTarget:
    store: ContentStore[Any]
    factory: Callable[..., Any]
    validate: FieldsValidator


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
        validated = [self._validated_fields(item) for item in items]
        jobs: list[TranslationJob] = []
        for item, fields in zip(items, validated, strict=True):
            target = self._targets[item.entity_type]
            entity = target.factory(**fields)
            target.store.add(entity)
            self._translations.upsert(
                item.entity_type, entity.id, locale, item.texts, TranslationSource.HUMAN
            )
            if item.texts:
                jobs.append(TranslationJob(item.entity_type, entity.id, locale, tuple(item.texts)))
        self._transaction.commit()
        return jobs

    def _validated_fields(self, item: SeedItem) -> dict[str, Any]:
        try:
            return self._targets[item.entity_type].validate(item.fields)
        except ValueError as error:
            raise InvalidSeedDataError(
                f"Invalid {item.entity_type.value} data: {error}",
                details={"entity_type": item.entity_type.value},
            ) from error
