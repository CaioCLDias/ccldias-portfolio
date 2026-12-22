import json
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2 as httpx
import pytest

from app.domain.locale import Locale
from app.integrations.anthropic_translator import AnthropicTranslator
from app.services.translation import TranslationFailedError


class StubMessages:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.response


def reply(payload: object, stop_reason: str = "end_turn") -> SimpleNamespace:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return SimpleNamespace(
        stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)]
    )


def translator_with(messages: StubMessages) -> AnthropicTranslator:
    translator = AnthropicTranslator(api_key="test", model="claude-haiku-5-5", timeout_seconds=5)
    translator._client = SimpleNamespace(messages=messages)  # type: ignore[assignment]
    return translator


def test_sends_structured_request_and_returns_translations() -> None:
    messages = StubMessages(reply({"description": "Chat platform"}))

    result = translator_with(messages).translate(
        {"description": "Plataforma de chat"}, Locale.PT, Locale.EN
    )

    assert result == {"description": "Chat platform"}
    assert messages.kwargs["model"] == "claude-haiku-5-5"
    schema = messages.kwargs["output_config"]["format"]["schema"]
    assert schema["required"] == ["description"] and schema["additionalProperties"] is False
    assert messages.kwargs["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "Brazilian Portuguese" in messages.kwargs["messages"][0]["content"]


def test_empty_input_makes_no_call() -> None:
    messages = StubMessages()

    assert translator_with(messages).translate({}, Locale.PT, Locale.EN) == {}
    assert messages.kwargs == {}


@pytest.mark.parametrize(
    "response",
    [
        reply({"description": "x"}, stop_reason="max_tokens"),
        reply("not json"),
        reply({"other": "x"}),
    ],
)
def test_unusable_responses_raise(response: SimpleNamespace) -> None:
    with pytest.raises(TranslationFailedError):
        translator_with(StubMessages(response)).translate(
            {"description": "a"}, Locale.PT, Locale.EN
        )


def test_api_errors_become_domain_errors() -> None:
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.APIConnectionError(request=request)

    with pytest.raises(TranslationFailedError):
        translator_with(StubMessages(error=error)).translate({"d": "a"}, Locale.PT, Locale.EN)
