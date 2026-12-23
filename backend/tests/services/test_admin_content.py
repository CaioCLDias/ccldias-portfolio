import pytest

from app.domain.accounts import AuditAction
from app.domain.content import EntityType, ProjectKind, TranslationSource
from app.domain.locale import Locale
from app.models import Project
from app.repositories.content import DuplicateContentError
from app.services.admin_content import (
    AdminContentDependencies,
    AdminContentService,
    ContentNotFoundError,
    ContentWrite,
    UnknownTextFieldError,
)
from app.services.auth import AdminPrincipal
from tests.fakes.admin import FakeAuditTrail, FakeTransaction
from tests.fakes.content import FakeContentStore, FakeTranslationQueue, FakeTranslationStore

ADMIN = AdminPrincipal(user_id=1, email="a@b.c", session_id=1, csrf_token_hash="x")
FIELDS = {
    "slug": "olla-chat",
    "name": "Olla Chat",
    "kind": ProjectKind.PERSONAL,
    "url": None,
    "repository_url": None,
    "technologies": ["Laravel"],
    "featured": True,
    "sort_order": 0,
}


class Harness:
    def __init__(self) -> None:
        self.store: FakeContentStore[Project] = FakeContentStore(unique=lambda p: p.slug)
        self.translations = FakeTranslationStore()
        self.queue = FakeTranslationQueue()
        self.audit = FakeAuditTrail()
        self.tx = FakeTransaction()
        self.service = AdminContentService(
            EntityType.PROJECT,
            self.store,
            Project,
            AdminContentDependencies(self.translations, self.queue, self.audit, self.tx),
        )

    def create(self, **texts: str) -> int:
        write = ContentWrite(fields=FIELDS, locale=Locale.PT, texts=texts)
        return self.service.create(write, ADMIN).entity.id


@pytest.fixture
def h() -> Harness:
    return Harness()


def test_create_stores_human_text_and_queues_translation(h: Harness) -> None:
    entity_id = h.create(description="  Plataforma de chat  ")

    record = h.translations.value(entity_id, Locale.PT, "description")
    assert record is not None
    assert record.value == "Plataforma de chat"
    assert record.source is TranslationSource.HUMAN and record.reviewed
    [job] = h.queue.jobs
    assert (job.entity_id, job.source_locale, job.fields) == (
        entity_id,
        Locale.PT,
        ("description",),
    )
    assert h.audit.actions == [AuditAction.CONTENT_CREATED]
    assert h.tx.commits == 1


def test_save_without_texts_queues_nothing(h: Harness) -> None:
    h.create()

    assert h.queue.jobs == []


def test_unknown_text_field_is_rejected_before_any_write(h: Harness) -> None:
    with pytest.raises(UnknownTextFieldError) as error:
        h.create(title="not a project field")

    assert error.value.details["unknown"] == ["title"]
    assert h.store.items == [] and h.tx.commits == 0


def test_update_changes_fields_and_overrides_machine_text(h: Harness) -> None:
    entity_id = h.create(description="Plataforma")
    h.translations.upsert(
        EntityType.PROJECT,
        entity_id,
        Locale.EN,
        {"description": "Platform"},
        TranslationSource.MACHINE,
    )

    updated = h.service.update(
        entity_id,
        ContentWrite(
            fields={**FIELDS, "name": "Olla"}, locale=Locale.EN, texts={"description": "Chat"}
        ),
        ADMIN,
    )

    assert updated.entity.name == "Olla"
    record = h.translations.value(entity_id, Locale.EN, "description")
    assert record is not None and record.source is TranslationSource.HUMAN
    assert h.queue.jobs[-1].source_locale is Locale.EN


def test_duplicate_slug_is_a_conflict(h: Harness) -> None:
    h.create()

    with pytest.raises(DuplicateContentError):
        h.create()


def test_delete_removes_entity_and_its_translations(h: Harness) -> None:
    entity_id = h.create(description="Plataforma")

    h.service.delete(entity_id, ADMIN)

    assert h.store.items == []
    assert h.translations.records == []
    assert h.audit.actions[-1] == AuditAction.CONTENT_DELETED


@pytest.mark.parametrize("action", ["get", "delete"])
def test_missing_entity_raises_not_found(h: Harness, action: str) -> None:
    with pytest.raises(ContentNotFoundError):
        if action == "get":
            h.service.get(99)
        else:
            h.service.delete(99, ADMIN)


def test_list_includes_translations(h: Harness) -> None:
    h.create(description="Plataforma", details="Detalhes")

    [item] = h.service.list()

    assert {t.field for t in item.translations} == {"description", "details"}


def test_a_text_saved_empty_is_removed_and_not_translated(h: Harness) -> None:
    entity_id = h.create(description="Plataforma")
    h.translations.upsert(
        EntityType.PROJECT, entity_id, Locale.EN, {"description": "Old"}, TranslationSource.HUMAN
    )
    jobs = len(h.queue.jobs)

    h.service.update(
        entity_id, ContentWrite(fields=FIELDS, locale=Locale.EN, texts={"description": " "}), ADMIN
    )

    assert h.translations.value(entity_id, Locale.EN, "description") is None
    assert h.translations.value(entity_id, Locale.PT, "description") is not None
    assert len(h.queue.jobs) == jobs
