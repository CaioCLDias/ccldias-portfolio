from collections.abc import Sequence
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.domain.chat import ChatMode, Rating
from app.domain.locale import Locale


class AskedQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    flagged: bool


class QuestionPageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[AskedQuestionOut]
    total: int
