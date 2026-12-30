"""Visitors rating the chat's answers, so the admin can see which answers did not help."""

from typing import Protocol

from app.core.errors import NotFoundError
from app.domain.chat import Rating
from app.services.ports import Transaction


class AnswerNotFoundError(NotFoundError):
    code = "answer_not_found"
    default_message = "That answer cannot be rated."


class AnswerRatings(Protocol):
    def rate(self, feedback_token: str, rating: Rating | None) -> bool:
        """Sets the rating of the answer with this token; False when there is no such answer."""
        ...


class ChatFeedbackService:
    def __init__(self, ratings: AnswerRatings, transaction: Transaction) -> None:
        self._ratings = ratings
        self._transaction = transaction

    def rate(self, feedback_token: str, rating: Rating | None) -> None:
        """`None` takes a rating back."""
        if not self._ratings.rate(feedback_token, rating):
            raise AnswerNotFoundError()
        self._transaction.commit()
