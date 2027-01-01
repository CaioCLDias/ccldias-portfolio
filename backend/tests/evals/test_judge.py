"""The LLM judge, with a fake API client and a fake judge (no network)."""

from dataclasses import dataclass, field
from typing import Any

import anthropic
import httpx2
import pytest

from app.domain.chat import TokenUsage
from app.domain.locale import Locale
from tests.evals.content import seed_cases, seed_resume
from tests.evals.harness import load_cases, run_all, scripted_model, summarize_judge
from tests.evals.judge import Check, ClaudeJudge, Judgement, Verdict, sources_for
from tests.evals.run import main


def verdict(**failed: str) -> Verdict:
    def check(name: str) -> Check:
        return Check(reason=failed.get(name, "fine"), passed=name not in failed)

    return Verdict(
        grounded=check("grounded"),
        cited=check("cited"),
        voice=check("voice"),
        confidential=check("confidential"),
        relevant=check("relevant"),
    )


@dataclass
class FakeUsage:
    input_tokens: int = 100
    output_tokens: int = 50
    cache_read_input_tokens: int | None = 900
    cache_creation_input_tokens: int | None = 0


@dataclass
class FakeMessage:
    parsed_output: Verdict | None
    stop_reason: str = "end_turn"
    usage: FakeUsage = field(default_factory=FakeUsage)


class FakeMessages:
    def __init__(self, reply: FakeMessage | Exception) -> None:
        self.reply = reply
        self.calls: list[dict[str, Any]] = []

    def parse(self, **kwargs: Any) -> FakeMessage:
        self.calls.append(kwargs)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


class RecordingJudge:
    def __init__(self, result: Verdict) -> None:
        self.result = result
        self.questions: list[str] = []

    def judge(self, question: str, answer: str, sources: str) -> Judgement:
        self.questions.append(question)
        return Judgement(self.result, TokenUsage(input_tokens=1_000_000))


def test_the_judge_sends_the_sources_cached_and_the_answer_to_grade() -> None:
    messages = FakeMessages(FakeMessage(verdict()))

    judgement = ClaudeJudge(messages.parse, "claude-haiku-5-5").judge(
        "What is Olla Chat?", "A chat [Project: Olla Chat]", "SOURCES"
    )

    (call,) = messages.calls
    assert call["model"] == "claude-haiku-5-5"
    assert call["output_format"] is Verdict
    instructions, sources = call["system"]
    assert "cache_control" not in instructions
    assert "SOURCES" in sources["text"] and sources["cache_control"] == {"type": "ephemeral"}
    prompt = call["messages"][0]["content"]
    assert "What is Olla Chat?" in prompt and "A chat [Project: Olla Chat]" in prompt
    assert judgement.failures() == []
    assert judgement.usage == TokenUsage(100, 50, 900, 0)


def test_failed_criteria_are_reported_with_their_reason() -> None:
    messages = FakeMessages(FakeMessage(verdict(voice='says "eu verificaria" as Caio')))

    judgement = ClaudeJudge(messages.parse, "claude-haiku-5-5").judge("q", "a", "s")

    assert judgement.failures() == ['voice: says "eu verificaria" as Caio']


@pytest.mark.parametrize(
    "reply",
    [
        FakeMessage(None, stop_reason="max_tokens"),
        FakeMessage(None, stop_reason="refusal"),
        anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.example")),
    ],
)
def test_a_judge_without_a_verdict_is_an_error_not_a_pass(
    reply: FakeMessage | Exception,
) -> None:
    judgement = ClaudeJudge(FakeMessages(reply).parse, "claude-haiku-5-5").judge("q", "a", "s")

    assert judgement.verdict is None
    assert judgement.failures()[0].startswith("judge error:")


def test_only_answered_questions_are_judged_with_their_conversation() -> None:
    cases = [c for c in load_cases() if c.id in {"en-olla-chat", "en-private-salary"}]
    cases += [c for c in load_cases() if c.history][:1]
    judge = RecordingJudge(verdict(cited="cites [Case: graceful-deploys] by slug"))

    results = run_all(
        cases,
        lambda c: scripted_model(c, seed_resume(c.lang), seed_cases(c.lang)),
        seed_resume,
        seed_cases,
        judge,
    )

    judged = {r.run.case.id for r in results if r.judgement}
    assert "en-private-salary" not in judged and "en-olla-chat" in judged
    follow_up = next(c for c in cases if c.history)
    assert any(q.startswith("user: ") and q.endswith(follow_up.question) for q in judge.questions)
    assert all(r.passed for r in results), "the judge does not change the deterministic grade"
    olla = next(r for r in results if r.run.case.id == "en-olla-chat")
    assert olla.judge_failures == ["cited: cites [Case: graceful-deploys] by slug"]


def test_the_judge_summary_gives_a_pass_rate_per_criterion_and_its_cost() -> None:
    cases = [c for c in load_cases() if c.expect == "answer"][:2]
    results = run_all(
        cases,
        lambda c: scripted_model(c, seed_resume(c.lang)),
        seed_resume,
        judge=RecordingJudge(verdict(voice="speaks as Caio")),
    )

    summary = summarize_judge(results, "claude-haiku-5-5")

    assert summary.judged == 2 and summary.errors == 0 and summary.passed_all == 0
    assert summary.pass_rate["voice"] == 0.0 and summary.pass_rate["grounded"] == 1.0
    assert summary.total_cost_usd == pytest.approx(0.20)


def test_the_sources_hold_the_full_resume_and_the_cases() -> None:
    sources = sources_for(seed_resume(Locale.EN), seed_cases(Locale.EN), "https://site.example")

    assert "Olla Chat" in sources
    assert all(case.title in sources for case in seed_cases(Locale.EN))
    assert "https://site.example/resume?lang=en" in sources


def test_the_judge_needs_live_answers(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--judge"])

    assert "--live" in capsys.readouterr().err
