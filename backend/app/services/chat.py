"""The "Ask about Caio" chat: builds the prompt from the portfolio, drives the model and records
each question anonymously."""

import hashlib
import hmac
import logging
import secrets
import threading
import time
from collections.abc import Callable, Generator, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from app.core.errors import (
    BusinessRuleViolationError,
    ExternalServiceError,
    ServiceUnavailableError,
)
from app.domain.chat import (
    MAX_HISTORY_TURNS,
    MAX_QUESTION_LENGTH,
    ChatCompleted,
    ChatEvent,
    ChatMode,
    ChatTurn,
    DeclineReason,
    FinishReason,
    ModelEvent,
    ModelFinished,
    Source,
    TextDelta,
    TokenUsage,
    ToolResult,
    ToolSpec,
    ToolUsed,
)
from app.domain.locale import Locale
from app.schemas.content import ResumeOut
from app.services.chat_prompt import instructions, persona, render_context
from app.services.chat_tools import PortfolioToolbox
from app.services.ports import Clock

logger = logging.getLogger(__name__)

DECLINE_MESSAGES: Mapping[Locale, str] = {
    Locale.EN: (
        "I can only answer questions about Caio's professional experience, projects and skills. "
        "Feel free to ask me about those!"
    ),
    Locale.PT: (
        "Só consigo responder perguntas sobre a experiência profissional, os projetos e as "
        "habilidades do Caio. Fique à vontade para perguntar sobre isso!"
    ),
}


class ChatUnavailableError(ServiceUnavailableError):
    code = "chat_unavailable"
    default_message = "The chat is not available right now."


class ChatFailedError(ExternalServiceError):
    code = "chat_failed"
    default_message = "The assistant could not answer right now. Please try again."


class InvalidQuestionError(BusinessRuleViolationError):
    code = "invalid_question"
    default_message = f"Ask a question of 1 to {MAX_QUESTION_LENGTH} characters."


@dataclass(frozen=True, slots=True)
class ChatPrompt:
    """`instructions` and `context` are fixed per site language and day, so the model integration
    can cache them; `persona` is small and comes after them, so switching mode keeps the cache."""

    instructions: str
    context: str
    persona: str


class Toolbox(Protocol):
    @property
    def specs(self) -> list[ToolSpec]: ...
    def run(self, name: str, arguments: Mapping[str, object]) -> ToolResult: ...


class ChatModel(Protocol):
    def stream(
        self, prompt: ChatPrompt, conversation: Sequence[ChatTurn], toolbox: Toolbox
    ) -> Iterator[ModelEvent]: ...


class ResumeProvider(Protocol):
    def resume(self, locale: Locale) -> ResumeOut: ...


@dataclass(frozen=True, slots=True)
class QuestionRecord:
    """What is kept about a question: never the IP itself, only a hash that changes daily."""

    question: str
    locale: Locale
    mode: ChatMode
    answer: str | None
    ip_hash: str
    feedback_token: str
    outcome: str
    decline: DeclineReason | None
    tools: list[str]
    usage: TokenUsage
    latency_ms: int


class QuestionLog(Protocol):
    def record(self, entry: QuestionRecord) -> None: ...


class DailyIpHasher:
    """HMAC of the IP with a random key that lives only in memory and is replaced every day:
    questions from one visitor can be grouped within a day, but once the day's key is gone the
    IP cannot be recovered (not even by brute force) or followed across days."""

    def __init__(self, new_key: Callable[[], bytes] = lambda: secrets.token_bytes(32)) -> None:
        self._new_key = new_key
        self._day: date | None = None
        self._key = b""
        self._lock = threading.Lock()

    def digest(self, ip: str, day: date) -> str:
        with self._lock:
            if day != self._day:
                self._day, self._key = day, self._new_key()
            key = self._key
        return hmac.new(key, ip.encode(), hashlib.sha256).hexdigest()


def clean_question(question: str) -> str:
    text = question.strip()
    if not text or len(text) > MAX_QUESTION_LENGTH:
        raise InvalidQuestionError()
    return text


@dataclass(frozen=True, slots=True)
class ChatDependencies:
    model: ChatModel | None
    content: ResumeProvider
    log: QuestionLog
    ip_hasher: DailyIpHasher
    clock: Clock
    site_url: str
    new_token: Callable[[], str] = lambda: secrets.token_urlsafe(24)


@dataclass(slots=True)
class _Progress:
    tools: list[str] = field(default_factory=list)
    text: list[str] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)
    decline: DeclineReason | None = None
    stop: str | None = None
    usage: TokenUsage = field(default_factory=TokenUsage)

    def add(self, event: ToolUsed) -> None:
        self.tools.append(event.name)
        source = event.result.source
        if source is not None and source not in self.sources:
            self.sources.append(source)
        self.decline = event.result.decline or self.decline

    def finish(self) -> FinishReason:
        if self.stop == "refusal":
            self.decline = DeclineReason.MODEL_REFUSAL
        if self.decline is not None:
            return FinishReason.DECLINED
        if self.stop in {"max_tokens", "tool_limit"}:
            return FinishReason.TRUNCATED
        return FinishReason.ANSWERED


class ChatService:
    def __init__(self, deps: ChatDependencies) -> None:
        self._deps = deps

    def ask(
        self,
        question: str,
        history: Sequence[ChatTurn],
        locale: Locale,
        client_ip: str,
        mode: ChatMode = ChatMode.NORMAL,
    ) -> Generator[ChatEvent]:
        """Validates and prepares eagerly (errors surface before any streaming starts), then
        returns the lazy stream of answer events."""
        model = self._deps.model
        if model is None:
            raise ChatUnavailableError()
        text = clean_question(question)
        resume = self._deps.content.resume(locale)
        now = self._deps.clock.now()
        prompt = ChatPrompt(instructions(locale), render_context(resume, now.date()), persona(mode))
        toolbox = PortfolioToolbox(resume, self._deps.site_url)
        conversation = [*history[-MAX_HISTORY_TURNS:], ChatTurn("user", text)]
        ip_hash = self._deps.ip_hasher.digest(client_ip, now.date())
        return self._answer(model, prompt, conversation, toolbox, locale, mode, ip_hash)

    def _answer(
        self,
        model: ChatModel,
        prompt: ChatPrompt,
        conversation: list[ChatTurn],
        toolbox: Toolbox,
        locale: Locale,
        mode: ChatMode,
        ip_hash: str,
    ) -> Generator[ChatEvent]:
        started = time.perf_counter()
        progress = _Progress()
        token = self._deps.new_token()
        outcome = "error"
        try:
            for event in model.stream(prompt, conversation, toolbox):
                if isinstance(event, TextDelta):
                    progress.text.append(event.text)
                    yield event
                elif isinstance(event, ToolUsed):
                    progress.add(event)
                elif isinstance(event, ModelFinished):
                    progress.stop, progress.usage = event.stop, event.usage
            finish = progress.finish()
            outcome = finish.value
            if finish is FinishReason.DECLINED:
                yield TextDelta(DECLINE_MESSAGES[locale])
                yield ChatCompleted(finish, decline=progress.decline, feedback_token=token)
            else:
                yield ChatCompleted(finish, sources=progress.sources, feedback_token=token)
        except GeneratorExit:
            outcome = "aborted"
            raise
        finally:
            latency_ms = int((time.perf_counter() - started) * 1000)
            question = conversation[-1].text
            self._record(question, locale, mode, ip_hash, token, outcome, progress, latency_ms)

    def _record(
        self,
        question: str,
        locale: Locale,
        mode: ChatMode,
        ip_hash: str,
        token: str,
        outcome: str,
        progress: _Progress,
        latency_ms: int,
    ) -> None:
        record = QuestionRecord(
            question=question,
            locale=locale,
            mode=mode,
            answer="".join(progress.text) or None,
            ip_hash=ip_hash,
            feedback_token=token,
            outcome=outcome,
            decline=progress.decline,
            tools=progress.tools,
            usage=progress.usage,
            latency_ms=latency_ms,
        )
        try:
            self._deps.log.record(record)
        except Exception:  # the visitor already has the answer; a lost log line is not fatal
            logger.exception("Could not record a chat question")
