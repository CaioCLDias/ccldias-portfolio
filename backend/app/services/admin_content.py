from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from app.core.errors import BusinessRuleViolationError, NotFoundError
from app.domain.accounts import AuditAction
from app.domain.content import TRANSLATABLE_FIELDS, EntityType, TranslationSource
from app.domain.locale import Locale
from app.models import AuditLog
from app.repositories.admin import AuditTrail
from app.repositories.content import ContentStore
from app.repositories.translations import TranslationRecord, TranslationStore
from app.services.auth import AdminPrincipal
from app.services.ports import Transaction
from app.services.translation_jobs import TranslationJob, TranslationQueue


class ContentNotFoundError(NotFoundError):
    code = "content_not_found"
    default_message = "Content item not found."


class UnknownTextFieldError(BusinessRuleViolationError):
    code = "unknown_text_field"
    default_message = "One or more text fields do not exist for this content type."


class _Entity(Protocol):
    @property
    def id(self) -> int: ...


@dataclass(frozen=True, slots=True)
class AdminContent[M]:
    entity: M
    translations: list[TranslationRecord]


@dataclass(frozen=True, slots=True)
class ContentWrite:
    fields: Mapping[str, Any]
    locale: Locale
    texts: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class AdminContentDependencies:
    translations: TranslationStore
    queue: TranslationQueue
    audit: AuditTrail
    transaction: Transaction


class AdminContentService[M: _Entity]:
    """CRUD for one content type. Text written by the admin is human; the counterpart
    locale is queued for machine translation unless a human already wrote it."""

    def __init__(
        self,
        entity_type: EntityType,
        store: ContentStore[M],
        factory: Callable[..., M],
        deps: AdminContentDependencies,
    ) -> None:
        self._type = entity_type
        self._store = store
        self._factory = factory
        self._d = deps

    def list(self) -> list[AdminContent[M]]:
        return [self._with_translations(e) for e in self._store.list_all()]

    def get(self, entity_id: int) -> AdminContent[M]:
        return self._with_translations(self._require(entity_id))

    def create(self, data: ContentWrite, admin: AdminPrincipal) -> AdminContent[M]:
        texts = self._validated_texts(data.texts)
        entity = self._factory(**data.fields)
        self._store.add(entity)
        self._write_texts(entity.id, data.locale, texts)
        self._audit(AuditAction.CONTENT_CREATED, entity.id, admin)
        self._d.transaction.commit()
        self._queue_translation(entity.id, data.locale, texts)
        return self.get(entity.id)

    def update(self, entity_id: int, data: ContentWrite, admin: AdminPrincipal) -> AdminContent[M]:
        texts = self._validated_texts(data.texts)
        entity = self._require(entity_id)
        for name, value in data.fields.items():
            setattr(entity, name, value)
        self._store.save(entity)
        self._write_texts(entity_id, data.locale, texts)
        self._audit(AuditAction.CONTENT_UPDATED, entity_id, admin)
        self._d.transaction.commit()
        self._queue_translation(entity_id, data.locale, texts)
        return self.get(entity_id)

    def delete(self, entity_id: int, admin: AdminPrincipal) -> None:
        entity = self._require(entity_id)
        self._d.translations.delete_for_entity(self._type, entity_id)
        self._store.delete(entity)
        self._audit(AuditAction.CONTENT_DELETED, entity_id, admin)
        self._d.transaction.commit()

    def _require(self, entity_id: int) -> M:
        entity = self._store.get(entity_id)
        if entity is None:
            raise ContentNotFoundError(details={"type": self._type, "id": entity_id})
        return entity

    def _validated_texts(self, texts: Mapping[str, str]) -> dict[str, str]:
        unknown = sorted(set(texts) - set(TRANSLATABLE_FIELDS[self._type]))
        if unknown:
            raise UnknownTextFieldError(
                details={"unknown": unknown, "allowed": list(TRANSLATABLE_FIELDS[self._type])}
            )
        return {name: value.strip() for name, value in texts.items()}

    def _write_texts(self, entity_id: int, locale: Locale, texts: Mapping[str, str]) -> None:
        """A text saved empty is removed, so the machine translation may fill it again."""
        cleared = [name for name, value in texts.items() if not value]
        self._d.translations.delete_fields(self._type, entity_id, locale, cleared)
        self._d.translations.upsert(
            self._type, entity_id, locale, _filled(texts), TranslationSource.HUMAN
        )

    def _queue_translation(self, entity_id: int, locale: Locale, texts: Mapping[str, str]) -> None:
        filled = _filled(texts)
        if filled:
            self._d.queue.enqueue(TranslationJob(self._type, entity_id, locale, tuple(filled)))

    def _with_translations(self, entity: M) -> AdminContent[M]:
        return AdminContent(entity, self._d.translations.for_entity(self._type, entity.id))

    def _audit(self, action: AuditAction, entity_id: int, admin: AdminPrincipal) -> None:
        self._d.audit.record(
            AuditLog(
                action=action,
                admin_user_id=admin.user_id,
                entity_type=self._type,
                entity_id=entity_id,
            )
        )


def _filled(texts: Mapping[str, str]) -> dict[str, str]:
    return {name: value for name, value in texts.items() if value}
