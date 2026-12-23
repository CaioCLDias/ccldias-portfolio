from collections.abc import Generator, Iterator, Sequence
from typing import Literal

import anthropic
from anthropic.types import (
    ContentBlock,
    ContentBlockParam,
    Message,
    MessageParam,
    TextBlockParam,
    ToolChoiceParam,
    ToolParam,
    ToolResultBlockParam,
    Usage,
)

from app.domain.chat import ChatTurn, ModelEvent, ModelFinished, TextDelta, TokenUsage, ToolUsed
from app.services.chat import ChatFailedError, ChatPrompt, Toolbox

Stop = Literal["end_turn", "max_tokens", "refusal"]


class AnthropicChatModel:
    """`ChatModel` backed by the Claude API: streaming, a bounded tool loop, and prompt caching
    on the tools, instructions and portfolio context (the part shared by every question)."""

    def __init__(
        self, api_key: str, model: str, max_tokens: int, timeout_seconds: float, tool_rounds: int
    ) -> None:
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout_seconds, max_retries=1)
        self._model = model
        self._max_tokens = max_tokens
        self._tool_rounds = tool_rounds

    def stream(
        self, prompt: ChatPrompt, conversation: Sequence[ChatTurn], toolbox: Toolbox
    ) -> Iterator[ModelEvent]:
        system: list[TextBlockParam] = [
            {"type": "text", "text": prompt.instructions},
            {"type": "text", "text": prompt.context, "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": prompt.persona},
        ]
        tools: list[ToolParam] = [
            {"name": s.name, "description": s.description, "input_schema": s.input_schema}
            for s in toolbox.specs
        ]
        messages = [_message(turn) for turn in conversation]
        usage = TokenUsage()
        paragraphs = _Paragraphs()
        for round_number in range(self._tool_rounds + 1):
            # The last round may not call tools, so every question ends with an answer.
            choice: ToolChoiceParam = (
                {"type": "none"} if round_number == self._tool_rounds else {"type": "auto"}
            )
            message = yield from _separated(
                self._stream_once(system, tools, choice, messages), paragraphs
            )
            usage += _usage(message.usage)
            if message.stop_reason != "tool_use":
                yield ModelFinished(_stop(message.stop_reason), usage)
                return
            results: list[ContentBlockParam] = []
            for block in message.content:
                if block.type != "tool_use":
                    continue
                arguments = block.input if isinstance(block.input, dict) else {}
                result = toolbox.run(block.name, arguments)
                yield ToolUsed(block.name, result)
                if result.ends_turn:
                    yield ModelFinished("tool_ended", usage)
                    return
                results.append(_tool_result(block.id, result.content, result.is_error))
            messages.append({"role": "assistant", "content": _as_params(message.content)})
            messages.append({"role": "user", "content": results})
        yield ModelFinished("tool_limit", usage)

    def _stream_once(
        self,
        system: list[TextBlockParam],
        tools: list[ToolParam],
        choice: ToolChoiceParam,
        messages: list[MessageParam],
    ) -> Generator[ModelEvent, None, Message]:
        """Yields text as it arrives and returns the complete message.

        The start of each round's text is held back: if the round turns out to call a tool, that
        text was a preamble or the model thinking aloud (e.g. before declining) and is dropped.
        Answers stream normally once they pass the hold."""
        try:
            with self._client.messages.stream(
                model=self._model,
                max_tokens=self._max_tokens,
                system=system,
                tools=tools,
                tool_choice=choice,
                messages=messages,
                thinking={"type": "disabled"},
                output_config={"effort": "low"},
            ) as stream:
                held = _HeldText()
                for event in stream:
                    if event.type == "content_block_start" and event.content_block.type == (
                        "tool_use"
                    ):
                        held.drop()
                    elif event.type == "text":
                        yield from held.add(event.text)
                final: Message = stream.get_final_message()
                if final.stop_reason != "tool_use":
                    yield from held.release()
                return final
        except anthropic.APIError as exc:
            raise ChatFailedError() from exc


class _HeldText:
    """Text kept back until it is long enough to be an answer rather than a preamble."""

    LIMIT = 400

    def __init__(self) -> None:
        self._parts: list[str] = []
        self._size = 0
        self._streaming = False
        self._dropped = False

    def add(self, text: str) -> Iterator[TextDelta]:
        if self._dropped:
            return
        if self._streaming:
            yield TextDelta(text)
            return
        self._parts.append(text)
        self._size += len(text)
        if self._size >= self.LIMIT:
            yield from self.release()

    def release(self) -> Iterator[TextDelta]:
        if self._parts and not self._dropped:
            yield TextDelta("".join(self._parts))
        self._parts.clear()
        self._streaming = not self._dropped

    def drop(self) -> None:
        if not self._streaming:
            self._parts.clear()
            self._dropped = True


def _message(turn: ChatTurn) -> MessageParam:
    if turn.role == "assistant":
        return {"role": "assistant", "content": turn.text}
    return {"role": "user", "content": turn.text}


def _usage(usage: Usage) -> TokenUsage:
    return TokenUsage(
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cache_read_tokens=usage.cache_read_input_tokens or 0,
        cache_write_tokens=usage.cache_creation_input_tokens or 0,
    )


def _stop(reason: str | None) -> Stop:
    if reason == "max_tokens":
        return "max_tokens"
    if reason == "refusal":
        return "refusal"
    return "end_turn"


def _tool_result(tool_use_id: str, content: str, is_error: bool) -> ToolResultBlockParam:
    return {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": content,
        "is_error": is_error,
    }


def _as_params(blocks: Sequence[ContentBlock]) -> list[ContentBlockParam]:
    """Echo the assistant turn back: only text and tool calls (thinking is disabled)."""
    params: list[ContentBlockParam] = []
    for block in blocks:
        if block.type == "text":
            params.append({"type": "text", "text": block.text})
        elif block.type == "tool_use":
            params.append(
                {"type": "tool_use", "id": block.id, "name": block.name, "input": block.input}
            )
    return params


class _Paragraphs:
    """Whether any text reached the visitor yet, across tool rounds."""

    def __init__(self) -> None:
        self.started = False


def _separated(
    events: Generator[ModelEvent, None, Message], paragraphs: _Paragraphs
) -> Generator[ModelEvent, None, Message]:
    """Starts a new paragraph when a round writes text after an earlier round did, so text
    around a tool call does not run together."""
    pending = paragraphs.started
    while True:
        try:
            event = next(events)
        except StopIteration as done:
            message: Message = done.value
            return message
        if isinstance(event, TextDelta):
            if pending:
                pending = False
                yield TextDelta("\n\n")
            paragraphs.started = True
        yield event
