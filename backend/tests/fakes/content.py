from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.domain.content import EntityType, TranslationSource
from app.domain.locale import Locale
from app.models import Project
from app.repositories.content import DuplicateContentError
from app.repositories.translations import TranslatedText, TranslationRecord
from app.services.translation_jobs import TranslationJob


@dataclass
class FakeContentReader[T]:
    items: list[T] = field(default_factory=list)

    def list_all(self) -> Sequence[T]:
        return list(self.items)


@dataclass
class FakeProjectReader(FakeContentReader[Project]):
    def get_by_slug(self, slug: str) -> Project | None:
        return next((p for p in self.items if p.slug == slug), None)


@dataclass
class FakeTranslationReader:
    rows: dict[tuple[EntityType, int, Locale, str], str] = field(default_factory=dict)

    def add(self, entity_type: EntityType, entity_id: int, locale: Locale, **values: str) -> None:
        for name, value in values.items():
            self.rows[(entity_type, entity_id, locale, name)] = value

    def find(
        self, entity_type: EntityType, entity_ids: Sequence[int], locales: Sequence[Locale]
    ) -> Sequence[TranslatedText]:
        return [
            TranslatedText(entity_id, locale, name, value)
            for (etype, entity_id, locale, name), value in self.rows.items()
            if etype == entity_type and entity_id in entity_ids and locale in locales
        ]


@dataclass
class FakeContentStore[T]:
    """In-memory ContentStore; assigns ids like a database would."""

    items: list[T] = field(default_factory=list)
    unique: Callable[[T], object] | None = None

    def list_all(self) -> Sequence[T]:
        return list(self.items)

    def get(self, entity_id: int) -> T | None:
        return next((i for i in self.items if getattr(i, "id", None) == entity_id), None)

    def add(self, entity: T) -> None:
        self._check_unique(entity)
        entity.id = max((getattr(i, "id", 0) for i in self.items), default=0) + 1  # type: ignore[attr-defined]
        self.items.append(entity)

    def save(self, entity: T) -> None:
        self._check_unique(entity)

    def delete(self, entity: T) -> None:
        self.items.remove(entity)

    def _check_unique(self, entity: T) -> None:
        if self.unique is None:
            return
        key = self.unique(entity)
        if any(other is not entity and self.unique(other) == key for other in self.items):
            raise DuplicateContentError()


@dataclass
class FakeTranslationStore:
    records: list[TranslationRecord] = field(default_factory=list)

    def find(
        self, entity_type: EntityType, entity_ids: Sequence[int], locales: Sequence[Locale]
    ) -> Sequence[TranslatedText]:
        return [
            TranslatedText(r.entity_id, r.locale, r.field, r.value)
            for r in self.records
            if r.entity_type == entity_type and r.entity_id in entity_ids and r.locale in locales
        ]

    def for_entity(self, entity_type: EntityType, entity_id: int) -> list[TranslationRecord]:
        return [r for r in self.records if (r.entity_type, r.entity_id) == (entity_type, entity_id)]

    def get(self, translation_id: int) -> TranslationRecord | None:
        return next((r for r in self.records if r.id == translation_id), None)

    def upsert(
        self,
        entity_type: EntityType,
        entity_id: int,
        locale: Locale,
        values: Mapping[str, str],
        source: TranslationSource,
    ) -> None:
        for name, value in values.items():
            key = (entity_type, entity_id, locale, name)
            existing = next(
                (r for r in self.records if (r.entity_type, r.entity_id, r.locale, r.field) == key),
                None,
            )
            record = TranslationRecord(
                id=existing.id if existing else len(self.records) + 1,
                entity_type=entity_type,
                entity_id=entity_id,
                locale=locale,
                field=name,
                value=value,
                source=source,
                reviewed=source is TranslationSource.HUMAN,
                updated_at=None,
            )
            if existing:
                self.records[self.records.index(existing)] = record
            else:
                self.records.append(record)

    def mark_reviewed(self, translation_id: int) -> None:
        record = self.get(translation_id)
        if record:
            self.records[self.records.index(record)] = replace(record, reviewed=True)

    def delete_for_entity(self, entity_type: EntityType, entity_id: int) -> None:
        self.records = [
            r for r in self.records if (r.entity_type, r.entity_id) != (entity_type, entity_id)
        ]

    def delete_fields(
        self, entity_type: EntityType, entity_id: int, locale: Locale, fields: Collection[str]
    ) -> None:
        self.records = [
            r
            for r in self.records
            if (r.entity_type, r.entity_id, r.locale) != (entity_type, entity_id, locale)
            or r.field not in fields
        ]

    def value(self, entity_id: int, locale: Locale, name: str) -> TranslationRecord | None:
        return next(
            (
                r
                for r in self.records
                if (r.entity_id, r.locale, r.field) == (entity_id, locale, name)
            ),
            None,
        )


@dataclass
class FakeTranslationQueue:
    jobs: list[TranslationJob] = field(default_factory=list)

    def enqueue(self, job: TranslationJob) -> None:
        self.jobs.append(job)
