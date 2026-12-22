from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import ChatQuestion
from app.services.chat import QuestionRecord


class SqlAlchemyQuestionLog:
    """Writes after the answer has streamed, when the request's session is gone, so it opens
    a short session of its own."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    def record(self, entry: QuestionRecord) -> None:
        with self._session_factory() as session:
            session.add(
                ChatQuestion(
                    locale=entry.locale,
                    question=entry.question,
                    ip_hash=entry.ip_hash,
                    outcome=entry.outcome,
                    decline_reason=entry.decline.value if entry.decline else None,
                    tools=list(entry.tools),
                    usage=asdict(entry.usage),
                    latency_ms=entry.latency_ms,
                )
            )
            session.commit()

    def purge_before(self, cutoff: datetime) -> int:
        with self._session_factory() as session:
            result = session.execute(delete(ChatQuestion).where(ChatQuestion.created_at < cutoff))
            session.commit()
            return int(result.rowcount or 0)  # type: ignore[attr-defined]
