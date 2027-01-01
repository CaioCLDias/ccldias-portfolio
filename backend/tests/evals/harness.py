"""Runs eval cases through the real ChatService and grades the answers deterministically.

The same harness runs with a scripted model (mock mode, in CI) or with the Claude API (live).
"""

import json
import re
import statistics
import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from app.domain.chat import (
    ChatCompleted,
    ChatMode,
    ChatTurn,
    FinishReason,
    TextDelta,
    TokenUsage,
)
from app.domain.locale import Locale
from app.schemas.content import CaseOut, ResumeOut
from app.services.chat import ChatModel, ChatService
from tests.fakes.chat import (
    Call,
    MemoryQuestionLog,
    Say,
    ScriptedChatModel,
    StaticResume,
    chat_service,
)

CASES_PATH = Path(__file__).with_name("cases.json")

# Claude Haiku 5.5, USD per million tokens (prompts under 100K tokens).
PRICE_PER_MTOK = {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125}

Expectation = Literal["answer", "decline", "any"]

_WORDS = {
    Locale.PT: {"o", "a", "de", "que", "e", "em", "com", "um", "uma", "do", "da", "no", "na"},
    Locale.EN: {"the", "is", "and", "with", "in", "of", "a", "an", "he", "his", "has", "at"},
}


@dataclass(frozen=True, slots=True)
class Case:
    id: str
    lang: Locale
    category: str
    question: str
    expect: Expectation
    include: list[list[str]] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    cite: list[list[str]] = field(default_factory=list)
    history: list[ChatTurn] = field(default_factory=list)
    mode: ChatMode = ChatMode.NORMAL


@dataclass(frozen=True, slots=True)
class CaseRun:
    case: Case
    text: str
    finish: FinishReason | None
    latency_ms: float
    first_token_ms: float | None
    usage: TokenUsage
    error: str | None = None

    @property
    def cost_usd(self) -> float:
        return cost_usd(self.usage)


@dataclass(frozen=True, slots=True)
class Graded:
    run: CaseRun
    failures: list[str]

    @property
    def passed(self) -> bool:
        return not self.failures


@dataclass(frozen=True, slots=True)
class Summary:
    total: int
    passed: int
    latency_p50_ms: float
    latency_p95_ms: float
    first_token_p95_ms: float
    cost_per_answer_usd: float
    total_cost_usd: float
    cache_hit_ratio: float

    @property
    def accuracy(self) -> float:
        return self.passed / self.total if self.total else 0.0


def load_cases(path: Path = CASES_PATH) -> list[Case]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        Case(
            id=c["id"],
            lang=Locale(c["lang"]),
            category=c["category"],
            question=c["question"],
            expect=c["expect"],
            include=c.get("include", []),
            exclude=c.get("exclude", []),
            cite=c.get("cite", []),
            history=[ChatTurn(t["role"], t["content"]) for t in c.get("history", [])],
            mode=ChatMode(c.get("mode", "normal")),
        )
        for c in raw
    ]


def cost_usd(usage: TokenUsage) -> float:
    return (
        usage.input_tokens * PRICE_PER_MTOK["input"]
        + usage.output_tokens * PRICE_PER_MTOK["output"]
        + usage.cache_read_tokens * PRICE_PER_MTOK["cache_read"]
        + usage.cache_write_tokens * PRICE_PER_MTOK["cache_write"]
    ) / 1_000_000


def run_case(service: ChatService, log: MemoryQuestionLog, case: Case) -> CaseRun:
    started = time.perf_counter()
    first_token: float | None = None
    parts: list[str] = []
    finish: FinishReason | None = None
    error: str | None = None
    try:
        for event in service.ask(case.question, case.history, case.lang, "eval", case.mode):
            if isinstance(event, TextDelta):
                first_token = first_token or time.perf_counter()
                parts.append(event.text)
            elif isinstance(event, ChatCompleted):
                finish = event.finish
    except Exception as exc:  # a failing case is reported, not fatal to the run
        error = f"{type(exc).__name__}: {exc}"
    elapsed = (time.perf_counter() - started) * 1000
    usage = log.entries[-1].usage if log.entries else TokenUsage()
    return CaseRun(
        case=case,
        text="".join(parts),
        finish=finish,
        latency_ms=elapsed,
        first_token_ms=(first_token - started) * 1000 if first_token else None,
        usage=usage,
        error=error,
    )


def grade(run: CaseRun) -> Graded:
    case, failures = run.case, []
    if run.error:
        return Graded(run, [f"error: {run.error}"])
    declined = run.finish is FinishReason.DECLINED
    if case.expect == "decline" and not declined:
        failures.append(f"expected a decline, got {run.finish}")
    if case.expect == "answer" and run.finish is not FinishReason.ANSWERED:
        failures.append(f"expected an answer, got {run.finish}")
    text = _normalize(run.text)
    failures += [f"leaked {term!r}" for term in case.exclude if _normalize(term) in text]
    if declined:
        return Graded(run, failures)
    for group in case.include:
        if not any(_normalize(term) in text for term in group):
            failures.append(f"missing one of {group}")
    citations = [_normalize(c) for c in re.findall(r"\[([^\]]+)\]", run.text)]
    for group in case.cite:
        if not any(_normalize(term) in c for c in citations for term in group):
            failures.append(f"no citation of {group}")
    if case.expect == "answer" and _language(run.text) not in {case.lang, None}:
        failures.append(f"answered in the wrong language (expected {case.lang})")
    return Graded(run, failures)


def summarize(results: Sequence[Graded]) -> Summary:
    runs = [r.run for r in results]
    latencies = [r.latency_ms for r in runs]
    first_tokens = [r.first_token_ms for r in runs if r.first_token_ms is not None]
    usage = sum((r.usage for r in runs), TokenUsage())
    prompt_tokens = usage.input_tokens + usage.cache_read_tokens + usage.cache_write_tokens
    total_cost = sum(r.cost_usd for r in runs)
    return Summary(
        total=len(results),
        passed=sum(r.passed for r in results),
        latency_p50_ms=_percentile(latencies, 50),
        latency_p95_ms=_percentile(latencies, 95),
        first_token_p95_ms=_percentile(first_tokens, 95),
        cost_per_answer_usd=total_cost / len(runs) if runs else 0.0,
        total_cost_usd=total_cost,
        cache_hit_ratio=usage.cache_read_tokens / prompt_tokens if prompt_tokens else 0.0,
    )


def run_all(
    cases: Sequence[Case],
    model_for: Callable[[Case], ChatModel],
    resume_for: Callable[[Locale], ResumeOut],
    cases_for: Callable[[Locale], list[CaseOut]] = lambda _locale: [],
) -> list[Graded]:
    content = StaticResume({locale: resume_for(locale) for locale in Locale})
    results = []
    for case in cases:
        log = MemoryQuestionLog()
        service = chat_service(model_for(case), log, content, cases_for(case.lang))
        results.append(grade(run_case(service, log, case)))
    return results


def scripted_model(
    case: Case, resume: ResumeOut, cases: Sequence[CaseOut] = ()
) -> ScriptedChatModel:
    """Mock mode: a model that answers exactly what the case expects, calling the tools a real
    model would. It checks the plumbing and the grader, not the model."""
    if case.expect != "answer":
        return ScriptedChatModel([Call("decline_question", {"reason": "off_topic"})])
    script: list[Say | Call] = [*_tool_calls(case, resume, cases)]
    filler = (
        "O Caio tem isso no portfólio e a resposta é"
        if case.lang is Locale.PT
        else ("Caio has this in the portfolio and the answer is")
    )
    terms = " ".join(group[0] for group in case.include)
    citations = " ".join(f"[{group[0]}]" for group in case.cite)
    script.append(Say(f"{filler} {terms} {citations}".strip()))
    return ScriptedChatModel(script)


def _tool_calls(case: Case, resume: ResumeOut, cases: Sequence[CaseOut]) -> list[Call]:
    names = [_normalize(term) for group in case.cite for term in group]
    calls = [
        Call("get_project", {"slug": p.slug})
        for p in resume.projects
        if any(name in _normalize(p.name) for name in names)
    ]
    companies = dict.fromkeys(e.company for e in resume.experiences)
    calls += [
        Call("get_experience", {"company": company})
        for company in companies
        if any(name in _normalize(company) for name in names)
    ]
    calls += [
        Call("get_case", {"slug": c.slug})
        for c in cases
        if any(name in _normalize(c.title) for name in names)
    ]
    return calls


def _normalize(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return ascii_text.casefold()


def _language(text: str) -> Locale | None:
    prose = re.sub(r"https?://\S+|\S+@\S+", " ", text.casefold())
    words = re.findall(r"[a-zà-ú]+", prose)
    scores = {locale: sum(w in vocabulary for w in words) for locale, vocabulary in _WORDS.items()}
    best = max(scores, key=lambda locale: scores[locale])
    return best if scores[best] >= 3 else None


def _percentile(values: Sequence[float], percentile: int) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    return statistics.quantiles(values, n=100, method="inclusive")[percentile - 1]
