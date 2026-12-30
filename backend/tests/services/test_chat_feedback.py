import pytest

from app.domain.chat import Rating
from app.services.chat_feedback import AnswerNotFoundError, ChatFeedbackService
from tests.fakes.admin import FakeTransaction
from tests.fakes.chat import MemoryRatings

TOKEN = "feedback-token-0123456789"


def test_rates_an_answer_and_commits() -> None:
    ratings, transaction = MemoryRatings({TOKEN}), FakeTransaction()

    ChatFeedbackService(ratings, transaction).rate(TOKEN, Rating.DOWN)

    assert ratings.ratings == {TOKEN: Rating.DOWN}
    assert transaction.commits == 1


def test_a_rating_can_be_taken_back() -> None:
    ratings = MemoryRatings({TOKEN}, {TOKEN: Rating.UP})

    ChatFeedbackService(ratings, FakeTransaction()).rate(TOKEN, None)

    assert ratings.ratings == {TOKEN: None}


def test_an_unknown_token_is_not_found_and_nothing_is_committed() -> None:
    transaction = FakeTransaction()

    with pytest.raises(AnswerNotFoundError):
        ChatFeedbackService(MemoryRatings(), transaction).rate("someone-elses-token", Rating.UP)

    assert transaction.commits == 0
