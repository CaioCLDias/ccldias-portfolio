"""Dependency wiring: the only place where concrete implementations are chosen."""

from collections.abc import Callable, Iterator
from datetime import timedelta
from functools import lru_cache
from typing import Annotated

from fastapi import BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.api.background import BackgroundTranslationQueue
from app.core.config import Settings, get_settings
from app.core.database import SqlAlchemyDatabaseProbe, get_engine, get_session_factory
from app.core.security import Argon2PasswordHasher, FernetCipher, PyOtpTotp, new_token
from app.domain.locale import Locale
from app.integrations.anthropic_chat import AnthropicChatModel
from app.integrations.anthropic_translator import AnthropicTranslator
from app.integrations.images import PillowImageNormalizer
from app.integrations.object_storage import DisabledObjectStorage, R2ObjectStorage
from app.models import (
    Certification,
    Education,
    Experience,
    KnowledgeDenyTerm,
    KnowledgeEntry,
    Profile,
    Skill,
)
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
from app.repositories.content import SqlAlchemyContentRepository, SqlAlchemyProjectRepository
from app.repositories.media import SqlAlchemyMediaRepository, SqlAlchemyMediaUsage
from app.repositories.translations import (
    SqlAlchemyTranslationRepository,
    SqlAlchemyTranslationStore,
)
from app.services.admin_accounts import AdminAccountService
from app.services.admin_content import AdminContentDependencies
from app.services.auth import AuthDependencies, AuthService
from app.services.chat import ChatDependencies, ChatModel, ChatService, DailyIpHasher
from app.services.chat_feedback import ChatFeedbackService
from app.services.chat_questions import ChatQuestionsService
from app.services.health import DatabaseProbe, HealthService
from app.services.knowledge import (
    DenyListService,
    KnowledgeDependencies,
    KnowledgePublishingService,
)
from app.services.knowledge_cases import PublishedCases
from app.services.localization import ContentLocalizer
from app.services.media import ImageNormalizer, MediaDependencies, MediaService, ObjectStorage
from app.services.ports import SystemClock
from app.services.public_content import ContentReaders, PublicContentService
from app.services.translation import DisabledTranslator, TranslationService, Translator
from app.services.translation_jobs import TranslationJob, TranslationQueue
from app.services.translation_review import TranslationReviewService

SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_db_session() -> Iterator[Session]:
    with get_session_factory()() as session:
        yield session


DbSession = Annotated[Session, Depends(get_db_session)]


def get_database_probe() -> DatabaseProbe:
    return SqlAlchemyDatabaseProbe(get_engine())


def get_health_service(
    settings: SettingsDep,
    database: Annotated[DatabaseProbe, Depends(get_database_probe)],
) -> HealthService:
    return HealthService(version=settings.app_version, database=database)


def get_public_content_service(session: DbSession) -> PublicContentService:
    readers = ContentReaders(
        profiles=SqlAlchemyContentRepository(session, Profile, Profile.id),
        experiences=SqlAlchemyContentRepository(
            session, Experience, Experience.sort_order, Experience.start_date.desc()
        ),
        projects=SqlAlchemyProjectRepository(session),
        education=SqlAlchemyContentRepository(
            session, Education, Education.sort_order, Education.start_date.desc()
        ),
        certifications=SqlAlchemyContentRepository(
            session, Certification, Certification.sort_order, Certification.issued_on.desc()
        ),
        skills=SqlAlchemyContentRepository(session, Skill, Skill.sort_order, Skill.name),
    )
    return PublicContentService(readers, ContentLocalizer(SqlAlchemyTranslationRepository(session)))


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
PublicContentDep = Annotated[PublicContentService, Depends(get_public_content_service)]
LocaleQuery = Annotated[Locale, Query(alias="lang", description="Content language.")]


@lru_cache
def _dummy_password_hash() -> str:
    return Argon2PasswordHasher().hash(new_token())


def get_auth_service(session: DbSession, settings: SettingsDep) -> AuthService:
    deps = AuthDependencies(
        users=SqlAlchemyAdminUserRepository(session),
        sessions=SqlAlchemyAdminSessionRepository(session),
        audit=SqlAlchemyAuditTrail(session),
        transaction=session,
        hasher=Argon2PasswordHasher(),
        cipher=FernetCipher(settings.data_encryption_key.get_secret_value()),
        totp=PyOtpTotp(),
        clock=SystemClock(),
    )
    return AuthService(
        deps,
        session_ttl=timedelta(minutes=settings.session_ttl_minutes),
        dummy_hash=_dummy_password_hash(),
    )


def build_admin_account_service(session: Session, settings: Settings) -> AdminAccountService:
    """Also used by the CLI, outside any request."""
    return AdminAccountService(
        users=SqlAlchemyAdminUserRepository(session),
        audit=SqlAlchemyAuditTrail(session),
        transaction=session,
        hasher=Argon2PasswordHasher(),
        cipher=FernetCipher(settings.data_encryption_key.get_secret_value()),
        totp=PyOtpTotp(),
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_translator() -> Translator:
    settings = get_settings()
    if settings.anthropic_api_key is None:
        return DisabledTranslator()
    return AnthropicTranslator(
        api_key=settings.anthropic_api_key.get_secret_value(),
        model=settings.translation_model,
        timeout_seconds=settings.translation_timeout_seconds,
    )


def run_translation_job(job: TranslationJob) -> None:
    """Runs outside the request, so it opens its own database session."""
    with get_session_factory()() as session:
        TranslationService(SqlAlchemyTranslationStore(session), get_translator(), session).run(job)


def get_translation_runner() -> Callable[[TranslationJob], None]:
    return run_translation_job


def get_translation_queue(
    tasks: BackgroundTasks,
    runner: Annotated[Callable[[TranslationJob], None], Depends(get_translation_runner)],
) -> TranslationQueue:
    return BackgroundTranslationQueue(tasks, runner)


TranslationQueueDep = Annotated[TranslationQueue, Depends(get_translation_queue)]


def get_admin_content_dependencies(
    session: DbSession, queue: TranslationQueueDep
) -> AdminContentDependencies:
    return AdminContentDependencies(
        translations=SqlAlchemyTranslationStore(session),
        queue=queue,
        audit=SqlAlchemyAuditTrail(session),
        transaction=session,
    )


AdminContentDepsDep = Annotated[AdminContentDependencies, Depends(get_admin_content_dependencies)]


def get_translation_review_service(session: DbSession) -> TranslationReviewService:
    return TranslationReviewService(
        SqlAlchemyTranslationStore(session), SqlAlchemyAuditTrail(session), session
    )


TranslationReviewDep = Annotated[TranslationReviewService, Depends(get_translation_review_service)]


def _deny_terms(session: Session) -> SqlAlchemyContentRepository[KnowledgeDenyTerm]:
    return SqlAlchemyContentRepository(session, KnowledgeDenyTerm, KnowledgeDenyTerm.term)


def get_knowledge_publishing_service(session: DbSession) -> KnowledgePublishingService:
    entries = SqlAlchemyContentRepository(
        session, KnowledgeEntry, KnowledgeEntry.sort_order, KnowledgeEntry.start_date.desc()
    )
    return KnowledgePublishingService(
        KnowledgeDependencies(
            entries=entries,
            translations=SqlAlchemyTranslationRepository(session),
            deny_terms=_deny_terms(session),
            audit=SqlAlchemyAuditTrail(session),
            transaction=session,
        )
    )


KnowledgePublishingDep = Annotated[
    KnowledgePublishingService, Depends(get_knowledge_publishing_service)
]


def get_deny_list_service(session: DbSession) -> DenyListService:
    return DenyListService(_deny_terms(session), SqlAlchemyAuditTrail(session), session)


DenyListDep = Annotated[DenyListService, Depends(get_deny_list_service)]


@lru_cache
def _chat_model(
    api_key: str, model: str, max_tokens: int, timeout_seconds: float, tool_rounds: int
) -> AnthropicChatModel:
    return AnthropicChatModel(api_key, model, max_tokens, timeout_seconds, tool_rounds)


def get_chat_model(settings: SettingsDep) -> ChatModel | None:
    if settings.anthropic_api_key is None:
        return None
    return _chat_model(
        settings.anthropic_api_key.get_secret_value(),
        settings.chat_model,
        settings.chat_max_tokens,
        settings.chat_timeout_seconds,
        settings.chat_tool_rounds,
    )


@lru_cache
def get_ip_hasher() -> DailyIpHasher:
    """One per process, so the day's in-memory key is shared by every request."""
    return DailyIpHasher()


def get_published_cases(session: DbSession, publishing: KnowledgePublishingDep) -> PublishedCases:
    experiences = SqlAlchemyContentRepository(session, Experience, Experience.id)
    localizer = ContentLocalizer(SqlAlchemyTranslationRepository(session))
    return PublishedCases(publishing, experiences, localizer)


def get_chat_service(
    content: PublicContentDep,
    settings: SettingsDep,
    model: Annotated[ChatModel | None, Depends(get_chat_model)],
    cases: Annotated[PublishedCases, Depends(get_published_cases)],
    deny_list: DenyListDep,
) -> ChatService:
    deps = ChatDependencies(
        model=model,
        content=content,
        log=SqlAlchemyQuestionLog(get_session_factory()),
        ip_hasher=get_ip_hasher(),
        clock=SystemClock(),
        site_url=settings.site_url,
        cases=cases,
        deny_list=deny_list,
    )
    return ChatService(deps)


ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]


def get_image_normalizer() -> ImageNormalizer:
    return PillowImageNormalizer()


@lru_cache
def _r2_storage(
    endpoint_url: str, access_key_id: str, secret_access_key: str, bucket: str, public_base_url: str
) -> R2ObjectStorage:
    return R2ObjectStorage(endpoint_url, access_key_id, secret_access_key, bucket, public_base_url)


def get_object_storage(settings: SettingsDep) -> ObjectStorage:
    endpoint, key_id, secret = (
        settings.r2_endpoint_url,
        settings.r2_access_key_id,
        settings.r2_secret_access_key,
    )
    if not (endpoint and key_id and secret):
        return DisabledObjectStorage()
    return _r2_storage(
        endpoint,
        key_id.get_secret_value(),
        secret.get_secret_value(),
        settings.r2_bucket,
        settings.media_public_base_url,
    )


def get_media_service(
    session: DbSession,
    normalizer: Annotated[ImageNormalizer, Depends(get_image_normalizer)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> MediaService:
    return MediaService(
        MediaDependencies(
            normalizer=normalizer,
            storage=storage,
            repository=SqlAlchemyMediaRepository(session),
            usage=SqlAlchemyMediaUsage(session),
            transaction=session,
        )
    )


MediaServiceDep = Annotated[MediaService, Depends(get_media_service)]


def get_chat_questions_service(session: DbSession) -> ChatQuestionsService:
    return ChatQuestionsService(SqlAlchemyQuestionHistory(session))


ChatQuestionsServiceDep = Annotated[ChatQuestionsService, Depends(get_chat_questions_service)]


def get_chat_feedback_service(session: DbSession) -> ChatFeedbackService:
    return ChatFeedbackService(SqlAlchemyAnswerRatings(session), transaction=session)


ChatFeedbackServiceDep = Annotated[ChatFeedbackService, Depends(get_chat_feedback_service)]
