from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.domain.content import EntityType, TranslationSource
from app.domain.locale import Locale
from app.models import Translation


@dataclass(frozen=True, slots=True)
class TranslatedText:
    entity_id: int
    locale: Locale
    field: str
    value: str


class TranslationReader(Protocol):
    def find(
        self, entity_type: EntityType, entity_ids: Sequence[int], locales: Sequence[Locale]
    ) -> Sequence[TranslatedText]: ...


class SqlAlchemyTranslationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def find(
        self, entity_type: EntityType, entity_ids: Sequence[int], locales: Sequence[Locale]
    ) -> Sequence[TranslatedText]:
        if not entity_ids:
            return []
        rows = self._session.scalars(
            select(Translation).where(
                Translation.entity_type == entity_type,
                Translation.entity_id.in_(entity_ids),
                Translation.locale.in_(locales),
            )
        )
        return [TranslatedText(r.entity_id, r.locale, r.field, r.value) for r in rows]


@dataclass(frozen=True, slots=True)
class TranslationRecord:
    id: int
    entity_type: EntityType
    entity_id: int
    locale: Locale
    field: str
    value: str
    source: TranslationSource
    reviewed: bool
    updated_at: datetime | None


class TranslationStore(Protocol):
    def for_entity(self, entity_type: EntityType, entity_id: int) -> list[TranslationRecord]: ...
    def get(self, translation_id: int) -> TranslationRecord | None: ...
    def upsert(
        self,
        entity_type: EntityType,
        entity_id: int,
        locale: Locale,
        values: Mapping[str, str],
        source: TranslationSource,
    ) -> None: ...
    def mark_reviewed(self, translation_id: int) -> None: ...
    def delete_for_entity(self, entity_type: EntityType, entity_id: int) -> None: ...
    def delete_fields(
        self, entity_type: EntityType, entity_id: int, locale: Locale, fields: Collection[str]
    ) -> None: ...


def _record(row: Translation) -> TranslationRecord:
    return TranslationRecord(
        id=row.id,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        locale=row.locale,
        field=row.field,
        value=row.value,
        source=row.source,
        reviewed=row.reviewed,
        updated_at=row.updated_at,
    )


class SqlAlchemyTranslationStore(SqlAlchemyTranslationRepository):
    def for_entity(self, entity_type: EntityType, entity_id: int) -> list[TranslationRecord]:
        rows = self._session.scalars(
            select(Translation)
            .where(Translation.entity_type == entity_type, Translation.entity_id == entity_id)
            .order_by(Translation.locale, Translation.field)
        )
        return [_record(r) for r in rows]

    def get(self, translation_id: int) -> TranslationRecord | None:
        row = self._session.get(Translation, translation_id)
        return _record(row) if row else None

    def upsert(
        self,
        entity_type: EntityType,
        entity_id: int,
        locale: Locale,
        values: Mapping[str, str],
        source: TranslationSource,
    ) -> None:
        if not values:
            return
        rows = [
            {
                "entity_type": entity_type,
                "entity_id": entity_id,
                "locale": locale,
                "field": field,
                "value": value,
                "source": source,
                "reviewed": source is TranslationSource.HUMAN,
            }
            for field, value in values.items()
        ]
        statement = insert(Translation).values(rows)
        self._session.execute(
            statement.on_conflict_do_update(
                index_elements=["entity_type", "entity_id", "locale", "field"],
                set_={
                    "value": statement.excluded.value,
                    "source": statement.excluded.source,
                    "reviewed": statement.excluded.reviewed,
                    "updated_at": func.now(),
                },
            )
        )

    def mark_reviewed(self, translation_id: int) -> None:
        self._session.execute(
            update(Translation).where(Translation.id == translation_id).values(reviewed=True)
        )

    def delete_for_entity(self, entity_type: EntityType, entity_id: int) -> None:
        self._session.execute(
            delete(Translation).where(
                Translation.entity_type == entity_type, Translation.entity_id == entity_id
            )
        )

    def delete_fields(
        self, entity_type: EntityType, entity_id: int, locale: Locale, fields: Collection[str]
    ) -> None:
        if not fields:
            return
        self._session.execute(
            delete(Translation).where(
                Translation.entity_type == entity_type,
                Translation.entity_id == entity_id,
                Translation.locale == locale,
                Translation.field.in_(fields),
            )
        )
