from collections import defaultdict
from collections.abc import Mapping, Sequence

from app.domain.content import EntityType
from app.domain.locale import DEFAULT_LOCALE, Locale
from app.repositories.translations import TranslationReader


class LocalizedTexts:
    """Translated fields of one entity. A missing field reads as an empty string."""

    def __init__(self, values: Mapping[str, str] | None = None) -> None:
        self._values = dict(values or {})

    def __getitem__(self, field: str) -> str:
        return self._values.get(field, "")


class ContentLocalizer:
    """Resolves translatable fields for a locale, falling back to the default locale (pt)."""

    def __init__(self, translations: TranslationReader) -> None:
        self._translations = translations

    def texts_for(
        self, entity_type: EntityType, entity_ids: Sequence[int], locale: Locale
    ) -> dict[int, LocalizedTexts]:
        fallback_chain = [locale] if locale is DEFAULT_LOCALE else [locale, DEFAULT_LOCALE]
        priority = {loc: rank for rank, loc in enumerate(fallback_chain)}

        best: dict[int, dict[str, tuple[int, str]]] = defaultdict(dict)
        for text in self._translations.find(entity_type, entity_ids, fallback_chain):
            rank = priority[text.locale]
            current = best[text.entity_id].get(text.field)
            if current is None or rank < current[0]:
                best[text.entity_id][text.field] = (rank, text.value)

        return {
            entity_id: LocalizedTexts(
                {field: value for field, (_, value) in best.get(entity_id, {}).items()}
            )
            for entity_id in entity_ids
        }

    def texts_of(self, entity_type: EntityType, entity_id: int, locale: Locale) -> LocalizedTexts:
        return self.texts_for(entity_type, [entity_id], locale)[entity_id]
