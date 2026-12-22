"""Single place where domain and framework errors become HTTP responses."""

import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import (
    AuthenticationError,
    BusinessRuleViolationError,
    ConflictError,
    DomainError,
    ExternalServiceError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitExceededError,
    ServiceUnavailableError,
)
from app.schemas.errors import ErrorBody, ErrorResponse

logger = logging.getLogger(__name__)

STATUS_BY_ERROR: Mapping[type[DomainError], int] = {
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
    BusinessRuleViolationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    AuthenticationError: status.HTTP_401_UNAUTHORIZED,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
    RateLimitExceededError: status.HTTP_429_TOO_MANY_REQUESTS,
    ExternalServiceError: status.HTTP_502_BAD_GATEWAY,
    ServiceUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
}

_HTTP_CODES: Mapping[int, str] = {
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
}


def _expect[E: Exception](exc: Exception, kind: type[E]) -> E:
    if not isinstance(exc, kind):  # registration bug, never a client error
        raise TypeError(f"Handler for {kind.__name__} received {type(exc).__name__}")
    return exc


def status_for(error: DomainError) -> int:
    """Resolve the status through the class hierarchy, so subclasses inherit the mapping."""
    for cls in type(error).__mro__:
        if cls in STATUS_BY_ERROR:
            return STATUS_BY_ERROR[cls]
    return status.HTTP_400_BAD_REQUEST


def error_response(
    status_code: int, code: str, message: str, details: Mapping[str, Any] | None = None
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=dict(details or {})))
    return JSONResponse(status_code=status_code, content=body.model_dump())


async def handle_domain_error(_: Request, exc: Exception) -> JSONResponse:
    error = _expect(exc, DomainError)
    return error_response(status_for(error), error.code, error.message, error.details)


async def handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    # Only location, message and type are returned: the rejected input is never echoed back.
    fields = [
        {"loc": list(err.get("loc", ())), "msg": err.get("msg", ""), "type": err.get("type", "")}
        for err in _expect(exc, RequestValidationError).errors()
    ]
    return error_response(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "validation_error",
        "The request payload is invalid.",
        {"fields": fields},
    )


async def handle_http_exception(_: Request, exc: Exception) -> JSONResponse:
    http_error = _expect(exc, StarletteHTTPException)
    code = _HTTP_CODES.get(http_error.status_code, "http_error")
    message = http_error.detail if isinstance(http_error.detail, str) else "HTTP error."
    return error_response(http_error.status_code, code, message)


async def handle_rate_limited(_: Request, exc: Exception) -> JSONResponse:
    _expect(exc, RateLimitExceeded)
    error = RateLimitExceededError()
    return error_response(status_for(error), error.code, error.message)


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR, "internal_error", "An unexpected error occurred."
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, handle_domain_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(RateLimitExceeded, handle_rate_limited)
    app.add_exception_handler(Exception, handle_unexpected_error)
