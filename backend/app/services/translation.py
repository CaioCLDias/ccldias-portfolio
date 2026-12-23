import logging
from collections.abc import Mapping
from typing import Protocol

from app.core.errors import ExternalServiceError
from app.domain.content import TranslationSource
from app.domain.locale import Locale
from app.repositories.translations import TranslationStore
from app.services.ports import Transaction
from app.services.translation_jobs import TranslationJob

logger = logging.getLogger(__name__)


class TranslationFailedError(ExternalServiceError):
    code = "translation_failed"
    default_message = "Automatic translation is unavailable right now."


class Translator(Protocol):
    def translate(self, texts: Mapping[str, str], source: Locale, target: Locale) -> dict[str, str]:
        """Translate every value; the result has exactly the same keys."""
        ...


class DisabledTranslator:
    """Used when no LLM credentials are configured (e.g. local development)."""

    def translate(self, texts: Mapping[str, str], source: Locale, target: Locale) -> dict[str, str]:
        raise TranslationFailedError("No translation provider is configured.")


class TranslationService:
    """Fills the counterpart locale with machine translations, never overwriting human text.
    Failures are logged and swallowed: the admin's save has already been committed."""

    def __init__(
        self, store: TranslationStore, translator: Translator, transaction: Transaction
    ) -> None:
        self._store = store
        self._translator = translator
        self._transaction = transaction

    def run(self, job: TranslationJob) -> None:
        target = job.source_locale.counterpart
        pending = self._pending_texts(job, target)
        if not pending:
            return
        try:
            translated = self._translator.translate(pending, job.source_locale, target)
        except ExternalServiceError:
            logger.warning(
                "Translation failed for %s #%s", job.entity_type, job.entity_id, exc_info=True
            )
            return
        values = {name: translated[name] for name in pending if translated.get(name)}
        self._store.upsert(
            job.entity_type, job.entity_id, target, values, TranslationSource.MACHINE
        )
        self._transaction.commit()

    def _pending_texts(self, job: TranslationJob, target: Locale) -> dict[str, str]:
        rows = self._store.for_entity(job.entity_type, job.entity_id)
        written_by_human = {
            r.field
            for r in rows
            if r.locale is target and r.source is TranslationSource.HUMAN and r.value.strip()
        }
        return {
            r.field: r.value
            for r in rows
            if r.locale is job.source_locale
            and r.field in job.fields
            and r.value.strip()
            and r.field not in written_by_human
        }
