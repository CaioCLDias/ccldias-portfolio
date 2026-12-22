from app.core.errors import NotFoundError
from app.domain.accounts import AuditAction
from app.models import AuditLog
from app.repositories.admin import AuditTrail
from app.repositories.translations import TranslationRecord, TranslationStore
from app.services.auth import AdminPrincipal
from app.services.ports import Transaction


class TranslationNotFoundError(NotFoundError):
    code = "translation_not_found"
    default_message = "Translation not found."


class TranslationReviewService:
    def __init__(
        self, store: TranslationStore, audit: AuditTrail, transaction: Transaction
    ) -> None:
        self._store = store
        self._audit = audit
        self._transaction = transaction

    def review(self, translation_id: int, admin: AdminPrincipal) -> TranslationRecord:
        if self._store.get(translation_id) is None:
            raise TranslationNotFoundError(details={"id": translation_id})
        self._store.mark_reviewed(translation_id)
        self._audit.record(
            AuditLog(
                action=AuditAction.TRANSLATION_REVIEWED,
                admin_user_id=admin.user_id,
                entity_type="translation",
                entity_id=translation_id,
            )
        )
        self._transaction.commit()
        reviewed = self._store.get(translation_id)
        assert reviewed is not None  # noqa: S101 - just read inside the same transaction
        return reviewed
