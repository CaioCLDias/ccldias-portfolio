from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.domain.chat import ChatMode, DeclineReason, Rating, TokenUsage
from app.domain.content import EntityType, ProjectKind, TranslationSource
from app.domain.knowledge import KnowledgeKind, KnowledgeStatus
from app.domain.locale import Locale
from app.models import AdminSession, AdminUser, AuditLog, ChatQuestion, Experience, KnowledgeEntry
from app.repositories.admin import (
    SqlAlchemyAdminSessionRepository,
    SqlAlchemyAdminUserRepository,
    SqlAlchemyAuditTrail,
)
from app.repositories.chat import (
    SqlAlchemyAnswerRatings,
    SqlAlchemyQuestionHistory,
    SqlAlchemyQuestionLog,
)
from app.repositories.content import (
    DuplicateContentError,
    MissingReferenceError,
    SqlAlchemyContentRepository,
    SqlAlchemyProjectRepository,
)
from app.repositories.translations import SqlAlchemyTranslationStore
from app.services.chat import QuestionRecord
from app.services.chat_questions import QuestionFilter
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
            mode=ChatMode.INTERVIEW,
            answer=None,
            ip_hash="a" * 64,
            feedback_token="token-a-0123456789",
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
    assert stored.mode is ChatMode.INTERVIEW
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
    log.record(
        QuestionRecord(
            "New?",
            Locale.EN,
            ChatMode.NORMAL,
            "Hi.",
            "c" * 64,
            "token-c-0123456789",
            "answered",
            None,
            [],
            TokenUsage(),
            5,
        )
    )

    assert log.purge_before(datetime(2025, 1, 1, tzinfo=UTC)) == 1
    assert [q.question for q in db.query(ChatQuestion)] == ["New?"]


def _question(text: str, outcome: str, mode: ChatMode, at: datetime) -> ChatQuestion:
    return ChatQuestion(
        locale=Locale.EN,
        mode=mode,
        question=text,
        answer=None,
        ip_hash="d" * 64,
        outcome=outcome,
        latency_ms=1,
        tools=[],
        usage={},
        created_at=at,
    )


def test_question_history_pages_newest_first_and_filters(db: Session) -> None:
    db.add_all(
        [
            _question("First?", "answered", ChatMode.NORMAL, datetime(2026, 1, 1, tzinfo=UTC)),
            _question("Second?", "declined", ChatMode.INTERVIEW, datetime(2026, 1, 2, tzinfo=UTC)),
            _question("Third?", "answered", ChatMode.INTERVIEW, datetime(2026, 1, 3, tzinfo=UTC)),
        ]
    )
    db.flush()
    history = SqlAlchemyQuestionHistory(db)

    page = history.page(QuestionFilter(), limit=2, offset=0)
    assert ([q.question for q in page.items], page.total) == (["Third?", "Second?"], 3)

    page = history.page(QuestionFilter(outcome="answered", mode=ChatMode.INTERVIEW), 10, 0)
    assert ([q.question for q in page.items], page.total) == (["Third?"], 1)


def test_answers_are_rated_by_token_and_filtered_by_rating(db: Session) -> None:
    rated = _question("Rated?", "answered", ChatMode.NORMAL, datetime(2026, 1, 1, tzinfo=UTC))
    rated.feedback_token = "token-rated-0123456789"
    db.add_all(
        [rated, _question("Other?", "answered", ChatMode.NORMAL, datetime(2026, 1, 2, tzinfo=UTC))]
    )
    db.flush()
    ratings = SqlAlchemyAnswerRatings(db)

    assert ratings.rate("token-rated-0123456789", Rating.DOWN) is True
    assert ratings.rate("no-such-token-0123456", Rating.UP) is False

    page = SqlAlchemyQuestionHistory(db).page(QuestionFilter(rating=Rating.DOWN), 10, 0)
    assert [(q.question, q.rating) for q in page.items] == [("Rated?", Rating.DOWN)]


def test_flagged_answers_are_stored_and_filtered(db: Session) -> None:
    log = SqlAlchemyQuestionLog(lambda: db)
    for question, flagged in (("Leaky?", True), ("Clean?", False)):
        log.record(
            QuestionRecord(
                question,
                Locale.EN,
                ChatMode.NORMAL,
                "An answer.",
                "e" * 64,
                f"token-{question[:-1].lower()}-0123456789",
                "answered",
                None,
                [],
                TokenUsage(),
                5,
                flagged=flagged,
            )
        )

    history = SqlAlchemyQuestionHistory(db)
    page = history.page(QuestionFilter(flagged=True), 10, 0)
    assert [(q.question, q.flagged) for q in page.items] == [("Leaky?", True)]
    assert history.page(QuestionFilter(flagged=False), 10, 0).total == 1


def test_knowledge_entries_keep_their_experience_and_translations(db: Session) -> None:
    experiences = SqlAlchemyContentRepository(db, Experience, Experience.sort_order)
    experiences.add(factories.experience(id=None, company="Acme", start_date=date(2024, 1, 1)))
    [experience] = experiences.list_all()
    entries = SqlAlchemyContentRepository(db, KnowledgeEntry, KnowledgeEntry.sort_order)
    entries.add(
        KnowledgeEntry(
            slug="graceful-deploys",
            kind=KnowledgeKind.PROBLEM_SOLVED,
            start_date=date(2026, 4, 1),
            technologies=["Kubernetes"],
            techniques=["graceful-shutdown"],
            experience_id=experience.id,
        )
    )
    [entry] = entries.list_all()
    SqlAlchemyTranslationStore(db).upsert(
        EntityType.KNOWLEDGE, entry.id, Locale.PT, {"title": "Deploy"}, TranslationSource.HUMAN
    )

    assert entry.status is KnowledgeStatus.DRAFT
    assert entry.techniques == ["graceful-shutdown"]
    assert [
        t.value for t in SqlAlchemyTranslationStore(db).for_entity(EntityType.KNOWLEDGE, entry.id)
    ] == ["Deploy"]
    experiences.delete(experience)
    db.refresh(entry)
    assert entry.experience_id is None


def test_a_missing_reference_is_a_domain_error(db: Session) -> None:
    entries = SqlAlchemyContentRepository(db, KnowledgeEntry, KnowledgeEntry.sort_order)

    with pytest.raises(MissingReferenceError):
        entries.add(
            KnowledgeEntry(
                slug="orphan",
                kind=KnowledgeKind.LESSON,
                start_date=date(2026, 1, 1),
                experience_id=999_999,
            )
        )
