from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from app.domain.chat import (
    ChatTurn,
    ModelEvent,
    ModelFinished,
    Rating,
    TextDelta,
    TokenUsage,
    ToolUsed,
)
from app.domain.content import ProjectKind
from app.domain.knowledge import DenyTerm, KnowledgeKind
from app.domain.locale import Locale
from app.schemas.content import CaseOut, ExperienceOut, ProfileOut, ProjectOut, ResumeOut
from app.services.chat import (
    ChatDependencies,
    ChatModel,
    ChatPrompt,
    ChatService,
    DailyIpHasher,
    QuestionRecord,
    Toolbox,
)
from app.services.chat_questions import AskedQuestion, QuestionFilter, QuestionPage

NOW = datetime(2026, 12, 21, 15, 0, tzinfo=UTC)


SITE_URL = "https://ccldias.example"


def resume(locale: Locale = Locale.EN) -> ResumeOut:
    return ResumeOut(
        locale=locale,
        profile=ProfileOut(
            full_name="Caio Dias",
            headline="Backend Software Engineer",
            summary="Backend developer and tech lead.",
            about="I work with PHP and Python.",
            email="contact@example.com",
            avatar_url=None,
            github_url="https://github.com/example",
            linkedin_url=None,
        ),
        experiences=[
            _experience("Acme", "Software Engineer", date(2023, 12, 1), None),
            _experience("Acme", "Intern", date(2021, 1, 1), date(2021, 7, 1)),
            _experience("Globex", "Java Intern", date(2018, 1, 1), date(2019, 1, 1)),
        ],
        projects=[
            _project("olla-chat", "Olla Chat", "Chat platform with LLMs."),
            _project("asp", "ASP", "B2B CRM."),
        ],
        education=[],
        certifications=[],
        skills=[],
    )


def _experience(company: str, title: str, start: date, end: date | None) -> ExperienceOut:
    return ExperienceOut(
        company=company,
        title=title,
        summary=f"{title} summary.",
        description=f"{title} at {company}, full description.",
        start_date=start,
        end_date=end,
        current=end is None,
        technologies=["Python"],
    )


def _project(slug: str, name: str, description: str) -> ProjectOut:
    return ProjectOut(
        slug=slug,
        name=name,
        kind=ProjectKind.PERSONAL,
        description=description,
        details=f"{name} details.",
        url=None,
        repository_url=f"https://github.com/example/{slug}",
        image_url=None,
        technologies=["Python"],
        featured=True,
    )


@dataclass(frozen=True, slots=True)
class Say:
    text: str


@dataclass(frozen=True, slots=True)
class Call:
    name: str
    arguments: Mapping[str, object]


@dataclass
class ScriptedChatModel:
    """Plays a fixed script: text deltas and tool calls (run through the real toolbox)."""

    script: Sequence[Say | Call] = ()
    stop: str = "end_turn"
    usage: TokenUsage = field(default_factory=lambda: TokenUsage(100, 20, 80, 0))
    error: Exception | None = None
    prompts: list[ChatPrompt] = field(default_factory=list)
    conversations: list[list[ChatTurn]] = field(default_factory=list)

    def stream(
        self, prompt: ChatPrompt, conversation: Sequence[ChatTurn], toolbox: Toolbox
    ) -> Iterator[ModelEvent]:
        self.prompts.append(prompt)
        self.conversations.append(list(conversation))
        for step in self.script:
            if isinstance(step, Say):
                yield TextDelta(step.text)
                continue
            result = toolbox.run(step.name, step.arguments)
            yield ToolUsed(step.name, result)
            if result.ends_turn:
                yield ModelFinished("tool_ended", self.usage)
                return
        if self.error is not None:
            raise self.error
        yield ModelFinished(self.stop, self.usage)  # type: ignore[arg-type]


@dataclass
class MemoryQuestionLog:
    entries: list[QuestionRecord] = field(default_factory=list)
    fail: bool = False

    def record(self, entry: QuestionRecord) -> None:
        if self.fail:
            raise RuntimeError("database down")
        self.entries.append(entry)


@dataclass
class StaticResume:
    by_locale: dict[Locale, ResumeOut] = field(default_factory=dict)

    def resume(self, locale: Locale) -> ResumeOut:
        return self.by_locale.get(locale) or resume(locale)


def case(slug: str = "graceful-deploys", place: str | None = None) -> CaseOut:
    return CaseOut(
        slug=slug,
        kind=KnowledgeKind.PROBLEM_SOLVED,
        title="How to deploy without dropping requests?",
        setting="a payments API on Kubernetes",
        place=place,
        start_date=date(2026, 4, 1),
        end_date=None,
        role="Implemented the shutdown handling and tuned the probes.",
        context="Rolling deploys several times a day.",
        problem="Pods were killed while still serving requests.",
        approach="Handled the termination signal and drained before stopping.",
        result="Deploys stopped dropping in-flight requests.",
        lesson="Readiness and liveness answer different questions.",
        technologies=["Kubernetes", "PHP-FPM", "Nginx"],
        techniques=["graceful-shutdown", "connection-draining"],
    )


@dataclass
class StaticCases:
    items: list[CaseOut] = field(default_factory=list)

    def cases(self, locale: Locale) -> list[CaseOut]:
        return list(self.items)


@dataclass
class StaticDenyList:
    items: list[DenyTerm] = field(default_factory=list)

    def terms(self) -> list[DenyTerm]:
        return list(self.items)


class FixedClock:
    def now(self) -> datetime:
        return NOW


FEEDBACK_TOKEN = "feedback-token-0123456789"


def chat_service(
    model: ChatModel | None,
    log: MemoryQuestionLog | None = None,
    content: StaticResume | None = None,
    cases: Sequence[CaseOut] = (),
    deny_terms: Sequence[DenyTerm] = (),
) -> ChatService:
    return ChatService(
        ChatDependencies(
            model=model,
            content=content or StaticResume(),
            log=log if log is not None else MemoryQuestionLog(),
            ip_hasher=DailyIpHasher(lambda: b"test-secret"),
            clock=FixedClock(),
            site_url=SITE_URL,
            new_token=lambda: FEEDBACK_TOKEN,
            cases=StaticCases(list(cases)),
            deny_list=StaticDenyList(list(deny_terms)),
        )
    )


@dataclass
class RecordingHistory:
    """Returns the given questions and remembers each page it was asked for."""

    items: list[AskedQuestion] = field(default_factory=list)
    calls: list[tuple[QuestionFilter, int, int]] = field(default_factory=list)

    def page(self, filters: QuestionFilter, limit: int, offset: int) -> QuestionPage:
        self.calls.append((filters, limit, offset))
        return QuestionPage(items=list(self.items), total=len(self.items))


@dataclass
class MemoryRatings:
    """Answers by feedback token; remembers each rating it was given."""

    tokens: set[str] = field(default_factory=set)
    ratings: dict[str, Rating | None] = field(default_factory=dict)

    def rate(self, feedback_token: str, rating: Rating | None) -> bool:
        if feedback_token not in self.tokens:
            return False
        self.ratings[feedback_token] = rating
        return True
