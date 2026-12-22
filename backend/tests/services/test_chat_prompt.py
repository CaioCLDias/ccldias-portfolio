from datetime import date

from app.domain.locale import Locale
from app.services.chat_prompt import instructions, render_context
from tests.fakes.chat import resume


def test_context_is_deterministic_and_complete() -> None:
    first = render_context(resume(), date(2026, 12, 21))

    assert first == render_context(resume(), date(2026, 12, 21))
    assert "- Software Engineer at Acme (2023-12 to present): Software Engineer summary." in first
    assert "- Olla Chat (slug: olla-chat, personal project): Chat platform with LLMs." in first
    assert "Contact: e-mail contact@example.com, GitHub https://github.com/example" in first
    assert first.endswith("Today's date: 2026-12-21")


def test_long_texts_stay_behind_the_tools() -> None:
    context = render_context(resume(), date(2026, 12, 21))

    assert "Olla Chat details." not in context
    assert "full description" not in context


def test_instructions_name_the_fallback_language() -> None:
    assert "use English" in instructions(Locale.EN)
    assert "use Brazilian Portuguese" in instructions(Locale.PT)
