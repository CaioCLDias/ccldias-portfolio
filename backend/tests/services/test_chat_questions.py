from app.domain.chat import ChatMode
from app.services.chat_questions import (
    MAX_PAGE_SIZE,
    ChatQuestionsService,
    QuestionFilter,
)
from tests.fakes.chat import RecordingHistory


def test_passes_the_filters_through() -> None:
    history = RecordingHistory()
    filters = QuestionFilter(outcome="declined", mode=ChatMode.INTERVIEW)

    ChatQuestionsService(history).recent(filters, 20, 40)

    assert history.calls == [(filters, 20, 40)]


def test_keeps_the_page_within_bounds() -> None:
    history = RecordingHistory()
    service = ChatQuestionsService(history)

    service.recent(QuestionFilter(), 10_000, -5)
    service.recent(QuestionFilter(), 0, 0)

    assert [(limit, offset) for _, limit, offset in history.calls] == [(MAX_PAGE_SIZE, 0), (1, 0)]
