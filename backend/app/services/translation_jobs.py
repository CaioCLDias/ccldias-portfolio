from dataclasses import dataclass
from typing import Protocol

from app.domain.content import EntityType
from app.domain.locale import Locale


@dataclass(frozen=True, slots=True)
class TranslationJob:
    """Translate `fields` of one entity from `source_locale` into its counterpart locale."""

    entity_type: EntityType
    entity_id: int
    source_locale: Locale
    fields: tuple[str, ...]


class TranslationQueue(Protocol):
    def enqueue(self, job: TranslationJob) -> None: ...
