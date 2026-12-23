from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.domain.chat import DeclineReason, TokenUsage
from app.domain.content import EntityType, ProjectKind, TranslationSource
from app.domain.locale import Locale
from app.models import AdminSession, AdminUser, AuditLog, ChatQuestion, Experience
from app.repositories.admin import (
    SqlAlchemyAdminSessionRepository,
    SqlAlchemyAdminUserRepository,
    SqlAlchemyAuditTrail,
)
from app.repositories.chat import SqlAlchemyQuestionLog
from app.repositories.content import (
    DuplicateContentError,
    SqlAlchemyContentRepository,
    SqlAlchemyProjectRepository,
)
from app.repositories.translations import SqlAlchemyTranslationStore
from app.services.chat import QuestionRecord
from tests.fakes import factories


def test_content_repository_orders_and_round_trips(db: Session) -> None:
    repo = SqlAlchemyContentRepository(
        db, Experience, Experience.sort_order, Experience.start_date.desc()
    )
    repo.add(
        factories.experience(id=None, company="Old", start_date=date(2020, 1, 1), sort_order=1)
    )
    repo.add(
        factories.experience(id=None, company="New", start_date=date(2024, 1, 1), sort_order=0)
    )

    assert [e.company for e in repo.list_all()] == ["New", "Old"]
    first = repo.list_all()[0]
    assert repo.get(first.id) is first
    assert first.technologies == ["Python"]


def test_project_slug_is_unique_and_searchable(db: Session) -> None:
    repo = SqlAlchemyProjectRepository(db)
    repo.add(factories.project(id=None, slug="olla", kind=ProjectKind.WORK))

    found = repo.get_by_slug("olla")
    assert found is not None and found.kind is ProjectKind.WORK
    assert repo.get_by_slug("missing") is None
    with pytest.raises(DuplicateContentError):
        repo.add(factories.project(id=None, slug="olla"))


def test_translation_upsert_find_review_and_delete(db: Session) -> None:
    store = SqlAlchemyTranslationStore(db)
    store.upsert(EntityType.PROJECT, 7, Locale.PT, {"description": "Chat"}, TranslationSource.HUMAN)
    store.upsert(
        EntityType.PROJECT, 7, Locale.EN, {"description": "Chat"}, TranslationSource.MACHINE
    )
    store.upsert(
        EntityType.PROJECT, 7, Locale.EN, {"description": "Chat app"}, TranslationSource.MACHINE
    )

    rows = store.for_entity(EntityType.PROJECT, 7)
    assert [(r.locale, r.value, r.reviewed) for r in rows] == [
        (Locale.EN, "Chat app", False),
        (Locale.PT, "Chat", True),
    ]
    found = store.find(EntityType.PROJECT, [7, 8], [Locale.EN])
    assert [t.value for t in found] == ["Chat app"]
    assert store.find(EntityType.PROJECT, [], [Locale.EN]) == []

    english = rows[0]
    store.mark_reviewed(english.id)
    reviewed = store.get(english.id)
    assert reviewed is not None and reviewed.reviewed is True
    assert store.get(999_999) is None

    store.delete_fields(EntityType.PROJECT, 7, Locale.EN, ["description"])
    assert [r.locale for r in store.for_entity(EntityType.PROJECT, 7)] == [Locale.PT]

    store.delete_for_entity(EntityType.PROJECT, 7)
    assert store.for_entity(EntityType.PROJECT, 7) == []


def test_admin_users_sessions_and_audit(db: Session) -> None:
    users = SqlAlchemyAdminUserRepository(db)
    sessions = SqlAlchemyAdminSessionRepository(db)
    user = AdminUser(email="a@b.co", password_hash="h", totp_secret_encrypted="e", is_active=True)
    users.add(user)

    assert users.get_by_email("a@b.co") is user
    assert users.get(user.id) is user
    session = AdminSession(
        token_hash="t" * 64,
        csrf_token_hash="c" * 64,
        admin_user_id=user.id,
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    sessions.add(session)
    assert sessions.get_by_token_hash("t" * 64) is session

    sessions.delete(session.id)
    db.expire_all()
    assert sessions.get_by_token_hash("t" * 64) is None

    SqlAlchemyAuditTrail(db).record(AuditLog(action="login_succeeded", admin_user_id=user.id))
    db.flush()
    assert db.query(AuditLog).count() == 1


def test_question_log_stores_the_question_without_the_ip(db: Session) -> None:
    SqlAlchemyQuestionLog(lambda: db).record(
        QuestionRecord(
            question="What is Olla Chat?",
            locale=Locale.EN,
            ip_hash="a" * 64,
            outcome="declined",
            decline=DeclineReason.OFF_TOPIC,
            tools=["decline_question"],
            usage=TokenUsage(input_tokens=10, output_tokens=2, cache_read_tokens=900),
            latency_ms=420,
        )
    )

    stored = db.query(ChatQuestion).one()
    assert (stored.question, stored.locale, stored.outcome) == (
        "What is Olla Chat?",
        Locale.EN,
        "declined",
    )
    assert stored.decline_reason == "off_topic"
    assert stored.tools == ["decline_question"]
    assert stored.usage["cache_read_tokens"] == 900
    assert stored.created_at is not None


def test_question_log_purges_old_questions(db: Session) -> None:
    log = SqlAlchemyQuestionLog(lambda: db)
    old = ChatQuestion(
        locale=Locale.PT,
        question="Old?",
        ip_hash="b" * 64,
        outcome="answered",
        latency_ms=1,
        tools=[],
        usage={},
        created_at=datetime(2020, 1, 1, tzinfo=UTC),
    )
    db.add(old)
    db.flush()
    log.record(QuestionRecord("New?", Locale.EN, "c" * 64, "answered", None, [], TokenUsage(), 5))

    assert log.purge_before(datetime(2025, 1, 1, tzinfo=UTC)) == 1
    assert [q.question for q in db.query(ChatQuestion)] == ["New?"]
