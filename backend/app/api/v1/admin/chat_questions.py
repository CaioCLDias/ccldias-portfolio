from typing import Annotated

from fastapi import APIRouter, Query

from app.api.admin_auth import CurrentAdmin
from app.api.deps import ChatQuestionsServiceDep
from app.domain.chat import ChatMode, QuestionOutcome, Rating
from app.schemas.chat_questions import QuestionPageOut
from app.services.chat_questions import MAX_PAGE_SIZE, QuestionFilter

router = APIRouter(prefix="/chat-questions", tags=["admin-chat-questions"])


@router.get("")
def list_questions(
    _: CurrentAdmin,
    service: ChatQuestionsServiceDep,
    outcome: QuestionOutcome | None = None,
    mode: ChatMode | None = None,
    rating: Rating | None = None,
    flagged: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> QuestionPageOut:
    filters = QuestionFilter(outcome=outcome, mode=mode, rating=rating, flagged=flagged)
    page = service.recent(filters, limit, offset)
    return QuestionPageOut.model_validate(page)
