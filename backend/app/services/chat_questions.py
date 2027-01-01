"""The questions visitors asked the chat, read back in the admin to find gaps in the content."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.domain.chat import ChatMode, QuestionOutcome, Rating
from app.domain.locale import Locale

MAX_PAGE_SIZE = 100


@dataclass(frozen=True, slots=True)
class QuestionFilter:
    outcome: QuestionOutcome | None = None
    mode: ChatMode | None = None
    rating: Rating | None = None
    flagged: bool | None = None


@dataclass(frozen=True, slots=True)
class AskedQuestion:
    id: int
    created_at: datetime
    locale: Locale
    mode: ChatMode
    question: str
    answer: str | None
    outcome: str
    decline_reason: str | None
    tools: Sequence[str]
    latency_ms: int
    rating: Rating | None
    flagged: bool = False


@dataclass(frozen=True, slots=True)
class QuestionPage:
    items: Sequence[AskedQuestion]
    total: int


class QuestionHistory(Protocol):
    def page(self, filters: QuestionFilter, limit: int, offset: int) -> QuestionPage: ...


class ChatQuestionsService:
    def __init__(self, history: QuestionHistory) -> None:
        self._history = history

    def recent(self, filters: QuestionFilter, limit: int, offset: int) -> QuestionPage:
        """Newest first, at most MAX_PAGE_SIZE at a time."""
        return self._history.page(filters, min(max(limit, 1), MAX_PAGE_SIZE), max(offset, 0))
