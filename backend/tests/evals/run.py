"""Run the chat evals.

    uv run python -m tests.evals.run              # mock model: checks plumbing and grading, free
    uv run python -m tests.evals.run --live       # Claude API (ANTHROPIC_API_KEY), costs money
    uv run python -m tests.evals.run --live --content db --only en-olla-chat --json out.json
    uv run python -m tests.evals.run --live --judge   # a second model grades each answer

Exits with status 1 when accuracy is below --min-accuracy.
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict
from pathlib import Path

from app.api.deps import get_public_content_service
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.domain.locale import Locale
from app.integrations.anthropic_chat import AnthropicChatModel
from app.schemas.content import ResumeOut
from app.services.chat import ChatModel
from tests.evals.content import seed_cases, seed_resume
from tests.evals.harness import (
    CHAT_MODEL,
    PRICES_PER_MTOK,
    Case,
    Graded,
    JudgeSummary,
    Summary,
    load_cases,
    run_all,
    scripted_model,
    summarize,
    summarize_judge,
)
from tests.evals.judge import ClaudeJudge, Judge


def api_key() -> str:
    key = get_settings().anthropic_api_key
    if key is None:
        raise SystemExit("Set ANTHROPIC_API_KEY (in backend/.env) to run the live evals.")
    return key.get_secret_value()


def live_model() -> ChatModel:
    settings = get_settings()
    model = AnthropicChatModel(
        api_key(),
        settings.chat_model,
        settings.chat_max_tokens,
        settings.chat_timeout_seconds,
        settings.chat_tool_rounds,
    )
    return model


def database_resume(locale: Locale) -> ResumeOut:
    with get_session_factory()() as session:
        return get_public_content_service(session).resume(locale)


def print_report(results: Sequence[Graded], summary: Summary) -> None:
    for result in results:
        run = result.run
        status = "PASS" if result.passed else "FAIL"
        print(
            f"{status}  {run.case.id:<24} {run.finish or '-':<10} "
            f"{run.latency_ms:7.0f} ms  ${run.cost_usd:.5f}"
        )
        for failure in result.failures:
            print(f"      - {failure}")
        for failure in result.judge_failures:
            print(f"      ~ {failure}")
        if not result.passed or result.judge_failures:
            print(f"      answer: {run.text[:300]!r}")
    print()
    print(f"Accuracy:            {summary.passed}/{summary.total} ({summary.accuracy:.0%})")
    print(f"Latency p50 / p95:   {summary.latency_p50_ms:.0f} ms / {summary.latency_p95_ms:.0f} ms")
    print(f"First token p95:     {summary.first_token_p95_ms:.0f} ms")
    print(f"Cost per answer:     ${summary.cost_per_answer_usd:.5f}")
    print(f"Total cost:          ${summary.total_cost_usd:.4f}")
    print(f"Prompt cache hits:   {summary.cache_hit_ratio:.0%} of prompt tokens")


def print_judge(judged: JudgeSummary, model: str) -> None:
    print()
    print(f"Judge ({model}):  {judged.passed_all}/{judged.judged} answers pass every criterion")
    for criterion, rate in judged.pass_rate.items():
        print(f"  {criterion:<13} {rate:.0%}")
    if judged.errors:
        print(f"  judge errors: {judged.errors}")
    print(f"  judge cost:    ${judged.total_cost_usd:.4f}")


def write_json(path: Path, results: Sequence[Graded], summary: Summary) -> None:
    payload = {
        "summary": asdict(summary) | {"accuracy": summary.accuracy},
        "cases": [
            {
                "id": r.run.case.id,
                "passed": r.passed,
                "failures": r.failures,
                "judge": r.judgement.verdict.model_dump()
                if r.judgement and r.judgement.verdict
                else None,
                "judge_failures": r.judge_failures,
                "finish": r.run.finish,
                "answer": r.run.text,
                "latency_ms": round(r.run.latency_ms),
                "first_token_ms": r.run.first_token_ms and round(r.run.first_token_ms),
                "cost_usd": r.run.cost_usd,
                "usage": asdict(r.run.usage),
            }
            for r in results
        ],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--live", action="store_true", help="call the Claude API (costs money)")
    parser.add_argument("--content", choices=["seed", "db"], default="seed")
    parser.add_argument("--only", nargs="*", default=[], help="case ids to run")
    parser.add_argument("--json", type=Path, help="write the full results to this file")
    parser.add_argument("--min-accuracy", type=float, default=0.9)
    parser.add_argument("--judge", action="store_true", help="grade answers with a second model")
    parser.add_argument("--judge-model", default=CHAT_MODEL, choices=sorted(PRICES_PER_MTOK))
    args = parser.parse_args(argv)
    if args.judge and not args.live:
        parser.error("--judge grades real answers: use it with --live")

    cases = [c for c in load_cases() if not args.only or c.id in args.only]
    resume_for: Callable[[Locale], ResumeOut] = (
        database_resume if args.content == "db" else seed_resume
    )
    if args.live:
        model = live_model()
        model_for: Callable[[Case], ChatModel] = lambda _case: model  # noqa: E731
    else:
        model_for = lambda case: scripted_model(  # noqa: E731
            case, resume_for(case.lang), seed_cases(case.lang)
        )

    judge: Judge | None = (
        ClaudeJudge.from_api_key(api_key(), args.judge_model) if args.judge else None
    )
    results = run_all(cases, model_for, resume_for, seed_cases, judge)
    summary = summarize(results)
    print_report(results, summary)
    if judge is not None:
        print_judge(summarize_judge(results, args.judge_model), args.judge_model)
    if args.json:
        write_json(args.json, results, summary)
    return 0 if summary.accuracy >= args.min_accuracy else 1


if __name__ == "__main__":
    sys.exit(main())
