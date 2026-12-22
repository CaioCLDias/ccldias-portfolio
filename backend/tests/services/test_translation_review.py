import pytest

from app.domain.accounts import AuditAction
from app.domain.content import EntityType, TranslationSource
from app.domain.locale import Locale
from app.services.auth import AdminPrincipal
from app.services.translation_review import TranslationNotFoundError, TranslationReviewService
from tests.fakes.admin import FakeAuditTrail, FakeTransaction
from tests.fakes.content import FakeTranslationStore

ADMIN = AdminPrincipal(user_id=1, email="a@b.c", session_id=1, csrf_token_hash="x")


def test_review_marks_machine_translation_as_reviewed() -> None:
    store = FakeTranslationStore()
    store.upsert(EntityType.SKILL, 1, Locale.EN, {"category": "Tools"}, TranslationSource.MACHINE)
    audit = FakeAuditTrail()

    reviewed = TranslationReviewService(store, audit, FakeTransaction()).review(1, ADMIN)

    assert reviewed.reviewed is True
    assert reviewed.source is TranslationSource.MACHINE
    assert audit.actions == [AuditAction.TRANSLATION_REVIEWED]


def test_review_unknown_translation_raises() -> None:
    service = TranslationReviewService(FakeTranslationStore(), FakeAuditTrail(), FakeTransaction())

    with pytest.raises(TranslationNotFoundError):
        service.review(42, ADMIN)
