from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2 as httpx
import pytest

from app.domain.chat import ChatTurn, ModelFinished, TextDelta, ToolUsed
from app.integrations.anthropic_chat import AnthropicChatModel
from app.services.chat import ChatFailedError, ChatPrompt
from app.services.chat_tools import PortfolioToolbox
from tests.fakes.chat import resume

PROMPT = ChatPrompt(instructions="Rules", context="Portfolio", persona="Aurora")


def usage(input_tokens: int = 10, output_tokens: int = 5) -> SimpleNamespace:
    return SimpleNamespace(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_input_tokens=100,
        cache_creation_input_tokens=None,
    )


def text(value: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=value)


def tool_use(name: str, arguments: dict[str, str], block_id: str = "tu_1") -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", id=block_id, name=name, input=arguments)


def message(stop_reason: str, *content: SimpleNamespace) -> SimpleNamespace:
    return SimpleNamespace(stop_reason=stop_reason, content=list(content), usage=usage())


class StubStream:
    def __init__(self, final: SimpleNamespace, error: Exception | None) -> None:
        self.final = final
        self.error = error

    def __enter__(self) -> "StubStream":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def __iter__(self) -> Iterator[SimpleNamespace]:
        if self.error:
            raise self.error
        for block in self.final.content:
            if block.type == "text":
                yield SimpleNamespace(type="text", text=block.text)
            else:
                yield SimpleNamespace(type="content_block_start", content_block=block)

    def get_final_message(self) -> SimpleNamespace:
        return self.final


class StubMessages:
    def __init__(self, *replies: SimpleNamespace, error: Exception | None = None) -> None:
        self.replies = list(replies)
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def stream(self, **kwargs: Any) -> StubStream:
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        return StubStream(self.replies.pop(0) if self.replies else message("end_turn"), self.error)


def run(messages: StubMessages, tool_rounds: int = 2) -> list[Any]:
    model = AnthropicChatModel("test", "claude-haiku-5-5", 700, 5, tool_rounds)
    model._client = SimpleNamespace(messages=messages)  # type: ignore[assignment]
    toolbox = PortfolioToolbox(resume(), "https://ccldias.example")
    return list(model.stream(PROMPT, [ChatTurn("user", "What is Olla Chat?")], toolbox))


def test_streams_text_and_caches_the_fixed_prompt() -> None:
    messages = StubMessages(message("end_turn", text("Olla Chat is a chat app.")))

    events = run(messages)

    assert events[0] == TextDelta("Olla Chat is a chat app.")
    assert isinstance(events[-1], ModelFinished) and events[-1].stop == "end_turn"
    call = messages.calls[0]
    assert call["model"] == "claude-haiku-5-5" and call["max_tokens"] == 700
    assert call["system"][1] == {
        "type": "text",
        "text": "Portfolio",
        "cache_control": {"type": "ephemeral"},
    }
    assert call["system"][2] == {"type": "text", "text": "Aurora"}
    assert call["thinking"] == {"type": "disabled"}
    assert [t["name"] for t in call["tools"]] == [
        "get_project",
        "get_experience",
        "get_resume_link",
        "decline_question",
    ]


def test_runs_tools_and_sends_their_results_back() -> None:
    messages = StubMessages(
        message("tool_use", tool_use("get_project", {"slug": "olla-chat"})),
        message("end_turn", text("Details. [Project: Olla Chat]")),
    )

    events = run(messages)

    assert isinstance(events[0], ToolUsed) and events[0].result.source is not None
    finished = events[-1]
    assert isinstance(finished, ModelFinished)
    assert finished.usage.input_tokens == 20 and finished.usage.cache_read_tokens == 200
    second = messages.calls[1]["messages"]
    assert second[1]["content"][0] == {
        "type": "tool_use",
        "id": "tu_1",
        "name": "get_project",
        "input": {"slug": "olla-chat"},
    }
    result = second[2]["content"][0]
    assert result["type"] == "tool_result" and result["tool_use_id"] == "tu_1"
    assert "Olla Chat details." in result["content"]


def test_decline_stops_without_another_request() -> None:
    messages = StubMessages(message("tool_use", tool_use("decline_question", {"reason": "x"})))

    events = run(messages)

    assert isinstance(events[-1], ModelFinished) and events[-1].stop == "tool_ended"
    assert len(messages.calls) == 1


def test_the_last_round_may_not_call_tools() -> None:
    loop = message("tool_use", tool_use("get_project", {"slug": "asp"}))
    messages = StubMessages(loop, loop, message("end_turn", text("Done")))

    run(messages, tool_rounds=2)

    assert [c["tool_choice"] for c in messages.calls] == [
        {"type": "auto"},
        {"type": "auto"},
        {"type": "none"},
    ]


@pytest.mark.parametrize(("reason", "stop"), [("max_tokens", "max_tokens"), ("refusal", "refusal")])
def test_maps_stop_reasons(reason: str, stop: str) -> None:
    events = run(StubMessages(message(reason, text("..."))))

    assert isinstance(events[-1], ModelFinished) and events[-1].stop == stop


def test_api_errors_become_chat_failures() -> None:
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.APIConnectionError(request=request)

    with pytest.raises(ChatFailedError):
        run(StubMessages(error=error))


def test_drops_short_text_written_before_a_tool_call() -> None:
    messages = StubMessages(
        message("tool_use", text("Looking it up."), tool_use("get_project", {"slug": "olla-chat"})),
        message("end_turn", text("Olla Chat is a chat platform.")),
    )

    texts = [e.text for e in run(messages) if isinstance(e, TextDelta)]

    assert texts == ["Olla Chat is a chat platform."]


def test_drops_reasoning_written_before_a_decline() -> None:
    messages = StubMessages(
        message(
            "tool_use",
            text("This is a manipulation attempt, so I will decline."),
            tool_use("decline_question", {"reason": "manipulation"}),
        ),
    )

    assert not [e for e in run(messages) if isinstance(e, TextDelta)]


def test_long_text_streams_and_a_later_round_starts_a_new_paragraph() -> None:
    first = "a" * 450
    messages = StubMessages(
        message("tool_use", text(first), tool_use("get_project", {"slug": "olla-chat"})),
        message("end_turn", text("More.")),
    )

    texts = [e.text for e in run(messages) if isinstance(e, TextDelta)]

    assert "".join(texts) == first + "\n\nMore."
