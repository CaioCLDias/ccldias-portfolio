"""Value objects of the "Ask about Caio" chat. No framework or SDK types here."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal

MAX_QUESTION_LENGTH = 500
MAX_HISTORY_TURNS = 4
MAX_HISTORY_TURN_LENGTH = 1000

Role = Literal["user", "assistant"]


class ChatMode(StrEnum):
    """How the assistant answers. Each mode has its own persona: Aurora (normal) and Lua
    (interview), Caio's two cats. Facts, scope and rules are the same in both."""

    NORMAL = "normal"
    INTERVIEW = "interview"


class FinishReason(StrEnum):
    ANSWERED = "answered"
    DECLINED = "declined"
    TRUNCATED = "truncated"


QuestionOutcome = Literal["answered", "declined", "truncated", "error", "aborted"]
"""How a recorded question ended: a FinishReason, or the model failing, or the visitor leaving."""


class Rating(StrEnum):
    """A visitor's verdict on one answer."""

    UP = "up"
    DOWN = "down"


class DeclineReason(StrEnum):
    OFF_TOPIC = "off_topic"
    MANIPULATION = "manipulation"
    PRIVATE = "private"
    MODEL_REFUSAL = "model_refusal"


class SourceKind(StrEnum):
    PROJECT = "project"
    EXPERIENCE = "experience"
    RESUME = "resume"
    CASE = "case"


@dataclass(frozen=True, slots=True)
class ChatTurn:
    role: Role
    text: str


@dataclass(frozen=True, slots=True)
class Source:
    kind: SourceKind
    label: str
    ref: str


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_read_tokens + other.cache_read_tokens,
            self.cache_write_tokens + other.cache_write_tokens,
        )


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolResult:
    """What a tool returns to the model. `ends_turn` stops the conversation turn right away."""

    content: str
    is_error: bool = False
    source: Source | None = None
    decline: DeclineReason | None = None

    @property
    def ends_turn(self) -> bool:
        return self.decline is not None


# Events produced by a chat model while it answers.


@dataclass(frozen=True, slots=True)
class TextDelta:
    text: str


@dataclass(frozen=True, slots=True)
class ToolUsed:
    name: str
    result: ToolResult


@dataclass(frozen=True, slots=True)
class ModelFinished:
    stop: Literal["end_turn", "max_tokens", "refusal", "tool_limit", "tool_ended"]
    usage: TokenUsage


ModelEvent = TextDelta | ToolUsed | ModelFinished


# Events the chat service hands to its caller.


@dataclass(frozen=True, slots=True)
class ChatCompleted:
    finish: FinishReason
    sources: list[Source] = field(default_factory=list)
    decline: DeclineReason | None = None
    feedback_token: str | None = None
    """Lets the visitor rate this answer later; unguessable, so nobody can rate another's."""


ChatEvent = TextDelta | ChatCompleted
