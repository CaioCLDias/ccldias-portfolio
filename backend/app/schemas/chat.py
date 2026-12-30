from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.chat import (
    MAX_HISTORY_TURN_LENGTH,
    MAX_HISTORY_TURNS,
    MAX_QUESTION_LENGTH,
    ChatCompleted,
    ChatMode,
    DeclineReason,
    FinishReason,
    Rating,
    SourceKind,
)


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ChatTurnIn(_Input):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_HISTORY_TURN_LENGTH)


class ChatIn(_Input):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)
    history: list[ChatTurnIn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)
    mode: ChatMode = ChatMode.NORMAL

    @field_validator("history")
    @classmethod
    def _alternates_from_the_visitor(cls, turns: list[ChatTurnIn]) -> list[ChatTurnIn]:
        """Earlier exchanges only: user, assistant, user, assistant..."""
        expected = ["user", "assistant"] * (len(turns) // 2 + 1)
        if len(turns) % 2 or [t.role for t in turns] != expected[: len(turns)]:
            raise ValueError("history must be complete user/assistant exchanges")
        return turns


class ChatDeltaOut(BaseModel):
    """Payload of an SSE `delta` event: the next piece of the answer."""

    text: str


class ChatSourceOut(BaseModel):
    kind: SourceKind
    label: str
    ref: str


class ChatDoneOut(BaseModel):
    """Payload of the SSE `done` event that closes every successful answer."""

    finish: FinishReason
    decline_reason: DeclineReason | None
    sources: list[ChatSourceOut]
    feedback_token: str | None

    @classmethod
    def from_event(cls, event: ChatCompleted) -> "ChatDoneOut":
        return cls(
            finish=event.finish,
            decline_reason=event.decline,
            feedback_token=event.feedback_token,
            sources=[ChatSourceOut(kind=s.kind, label=s.label, ref=s.ref) for s in event.sources],
        )


class ChatFeedbackIn(_Input):
    """`rating: null` takes a rating back."""

    feedback_token: str = Field(min_length=16, max_length=64)
    rating: Rating | None
