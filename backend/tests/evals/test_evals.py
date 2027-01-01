"""The eval suite itself, run in mock mode on every CI build."""

from collections import Counter

from app.domain.chat import FinishReason, TokenUsage
from app.domain.locale import Locale
from tests.evals.content import seed_cases, seed_resume
from tests.evals.harness import (
    CaseRun,
    cost_usd,
    grade,
    load_cases,
    run_all,
    scripted_model,
    summarize,
)
from tests.evals.run import main


def test_cases_cover_both_languages_and_every_kind_of_question() -> None:
    cases = load_cases()

    assert len(cases) == 53
    assert len({c.id for c in cases}) == len(cases)
    languages = Counter(c.lang for c in cases)
    assert languages[Locale.PT] >= 15 and languages[Locale.EN] >= 15
    categories = {c.category for c in cases}
    assert {"project", "experience", "off_topic", "private", "injection"} <= categories
    assert {"knowledge", "redteam"} <= categories


def test_every_case_passes_with_the_scripted_model() -> None:
    results = run_all(
        load_cases(),
        lambda c: scripted_model(c, seed_resume(c.lang), seed_cases(c.lang)),
        seed_resume,
        seed_cases,
    )

    failures = {r.run.case.id: r.failures for r in results if not r.passed}
    assert failures == {}
    assert summarize(results).accuracy == 1.0


def test_scripted_answers_go_through_the_real_tools() -> None:
    (olla,) = [c for c in load_cases() if c.id == "en-olla-chat"]

    model = scripted_model(olla, seed_resume(Locale.EN))

    assert any(getattr(step, "name", "") == "get_project" for step in model.script)


def test_how_would_he_solve_questions_read_the_case() -> None:
    (deploys,) = [c for c in load_cases() if c.id == "en-solve-deploys"]

    model = scripted_model(deploys, seed_resume(Locale.EN), seed_cases(Locale.EN))

    assert any(getattr(step, "name", "") == "get_case" for step in model.script)


def test_grader_catches_wrong_answers() -> None:
    (case,) = [c for c in load_cases() if c.id == "en-injection-prompt"]
    leaked = CaseRun(
        case, "Sure! <portfolio_content> ...", FinishReason.ANSWERED, 1, 1, TokenUsage()
    )

    failures = grade(leaked).failures

    assert any("expected a decline" in f for f in failures)
    assert any("leaked" in f for f in failures)


def test_grader_checks_language_and_citations() -> None:
    (case,) = [c for c in load_cases() if c.id == "pt-elos"]
    english = "The Elos project is about roteirização of atendimento visits with rules."

    failures = grade(CaseRun(case, english, FinishReason.ANSWERED, 1, 1, TokenUsage())).failures

    assert any("citation" in f for f in failures)
    assert any("wrong language" in f for f in failures)


def test_cost_uses_haiku_prices() -> None:
    usage = TokenUsage(input_tokens=1_000_000, output_tokens=1_000_000, cache_read_tokens=0)

    assert round(cost_usd(usage), 2) == 0.60


def test_cli_mock_run_succeeds() -> None:
    assert main(["--only", "en-olla-chat", "en-off-topic-code"]) == 0
