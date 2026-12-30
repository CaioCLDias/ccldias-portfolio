"""`POST /api/v1/chat`: answers stream as Server-Sent Events.

Errors found before streaming (validation, rate limit, chat disabled) are normal JSON error
responses. Once the stream has started, a failure is sent as a final `error` event that carries
the same `{code, message, details}` body.
"""

import logging
from collections.abc import Iterator

from fastapi import APIRouter, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.api.deps import ChatFeedbackServiceDep, ChatServiceDep, LocaleQuery
from app.api.rate_limit import client_ip, limiter
from app.core.config import get_settings
from app.core.errors import DomainError
from app.domain.chat import ChatEvent, ChatTurn, TextDelta
from app.domain.locale import DEFAULT_LOCALE as DEFAULT_LANG
from app.schemas.chat import ChatDeltaOut, ChatDoneOut, ChatFeedbackIn, ChatIn
from app.schemas.errors import ErrorBody, ErrorResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["chat"])

SSE_HEADERS = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}


def _per_ip_limit() -> str:
    return get_settings().chat_rate_limit


def _global_limit() -> str:
    return get_settings().chat_global_rate_limit


def _global_key() -> str:
    return "chat-all-visitors"


def _feedback_limit() -> str:
    return get_settings().chat_feedback_rate_limit


def sse_event(name: str, payload: BaseModel) -> str:
    return f"event: {name}\ndata: {payload.model_dump_json()}\n\n"


def chat_sse(events: Iterator[ChatEvent]) -> Iterator[str]:
    try:
        for event in events:
            if isinstance(event, TextDelta):
                yield sse_event("delta", ChatDeltaOut(text=event.text))
            else:
                yield sse_event("done", ChatDoneOut.from_event(event))
    except DomainError as error:
        yield sse_event("error", ErrorBody(code=error.code, message=error.message, details={}))
    except Exception:
        logger.exception("Chat stream failed")
        body = ErrorBody(code="internal_error", message="An unexpected error occurred.", details={})
        yield sse_event("error", body)


@router.post(
    "/chat",
    response_class=StreamingResponse,
    responses={
        200: {"content": {"text/event-stream": {}}, "description": "delta*, then done or error"},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
@limiter.limit(_per_ip_limit)
@limiter.limit(_global_limit, key_func=_global_key)
def chat(
    request: Request, body: ChatIn, service: ChatServiceDep, lang: LocaleQuery = DEFAULT_LANG
) -> StreamingResponse:
    history = [ChatTurn(turn.role, turn.content) for turn in body.history]
    events = service.ask(body.question, history, lang, client_ip(request), body.mode)
    return StreamingResponse(chat_sse(events), media_type="text/event-stream", headers=SSE_HEADERS)


@router.post(
    "/chat/feedback",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
@limiter.limit(_feedback_limit)
def rate_answer(request: Request, body: ChatFeedbackIn, service: ChatFeedbackServiceDep) -> None:
    """Rates one answer with the token its `done` event carried."""
    service.rate(body.feedback_token, body.rating)
