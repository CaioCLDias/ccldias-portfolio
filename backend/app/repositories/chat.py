from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime

from sqlalchemy import ColumnElement, delete, func, select, update
from sqlalchemy.orm import Session

from app.domain.chat import Rating
from app.models import ChatQuestion
from app.services.chat import QuestionRecord
from app.services.chat_questions import AskedQuestion, QuestionFilter, QuestionPage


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
                    mode=entry.mode,
                    question=entry.question,
                    answer=entry.answer,
                    ip_hash=entry.ip_hash,
                    feedback_token=entry.feedback_token,
                    outcome=entry.outcome,
                    decline_reason=entry.decline.value if entry.decline else None,
                    tools=list(entry.tools),
                    usage=asdict(entry.usage),
                    latency_ms=entry.latency_ms,
                    flagged=entry.flagged,
                )
            )
            session.commit()

    def purge_before(self, cutoff: datetime) -> int:
        with self._session_factory() as session:
            result = session.execute(delete(ChatQuestion).where(ChatQuestion.created_at < cutoff))
            session.commit()
            return int(result.rowcount or 0)  # type: ignore[attr-defined]


class SqlAlchemyQuestionHistory:
    def __init__(self, session: Session) -> None:
        self._session = session

    def page(self, filters: QuestionFilter, limit: int, offset: int) -> QuestionPage:
        conditions = _conditions(filters)
        total = self._session.scalar(
            select(func.count()).select_from(ChatQuestion).where(*conditions)
        )
        rows = self._session.scalars(
            select(ChatQuestion)
            .where(*conditions)
            .order_by(ChatQuestion.created_at.desc(), ChatQuestion.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return QuestionPage(items=[_asked(row) for row in rows], total=int(total or 0))


class SqlAlchemyAnswerRatings:
    def __init__(self, session: Session) -> None:
        self._session = session

    def rate(self, feedback_token: str, rating: Rating | None) -> bool:
        result = self._session.execute(
            update(ChatQuestion)
            .where(ChatQuestion.feedback_token == feedback_token)
            .values(rating=rating)
        )
        return bool(result.rowcount)  # type: ignore[attr-defined]


def _conditions(filters: QuestionFilter) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.outcome is not None:
        conditions.append(ChatQuestion.outcome == filters.outcome)
    if filters.mode is not None:
        conditions.append(ChatQuestion.mode == filters.mode)
    if filters.rating is not None:
        conditions.append(ChatQuestion.rating == filters.rating)
    if filters.flagged is not None:
        conditions.append(ChatQuestion.flagged.is_(filters.flagged))
    return conditions


def _asked(row: ChatQuestion) -> AskedQuestion:
    return AskedQuestion(
        id=row.id,
        created_at=row.created_at,
        locale=row.locale,
        mode=row.mode,
        question=row.question,
        answer=row.answer,
        outcome=row.outcome,
        decline_reason=row.decline_reason,
        tools=list(row.tools),
        latency_ms=row.latency_ms,
        rating=row.rating,
        flagged=row.flagged,
    )
