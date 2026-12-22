"""HTTP side of admin authentication: cookies, CSRF header and principal resolution."""

from datetime import datetime
from typing import Annotated

from fastapi import Cookie, Depends, Header, Request, Response

from app.api.deps import AuthServiceDep
from app.services.auth import AdminPrincipal, AuthService, IssuedSession, RequestContext

SESSION_COOKIE = "__Host-session"
CSRF_COOKIE = "__Host-csrf"
CSRF_HEADER = "X-CSRF-Token"


def request_context(request: Request) -> RequestContext:
    return RequestContext(
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


RequestContextDep = Annotated[RequestContext, Depends(request_context)]


def set_session_cookies(response: Response, issued: IssuedSession, now: datetime) -> None:
    max_age = int((issued.expires_at - now).total_seconds())
    for name, value, http_only in (
        (SESSION_COOKIE, issued.token, True),
        (CSRF_COOKIE, issued.csrf_token, False),  # readable by the SPA to echo in the header
    ):
        response.set_cookie(
            name,
            value,
            max_age=max_age,
            path="/",
            secure=True,
            httponly=http_only,
            samesite="strict",
        )


def clear_session_cookies(response: Response) -> None:
    for name in (SESSION_COOKIE, CSRF_COOKIE):
        response.delete_cookie(name, path="/", secure=True, samesite="strict")


def current_admin(
    service: AuthServiceDep,
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> AdminPrincipal:
    return service.authenticate(session_token)


CurrentAdmin = Annotated[AdminPrincipal, Depends(current_admin)]


def csrf_protected(
    principal: CurrentAdmin,
    csrf_token: Annotated[str | None, Header(alias=CSRF_HEADER)] = None,
) -> AdminPrincipal:
    """Authenticated admin whose request carries the session's CSRF token (for mutations)."""
    AuthService.verify_csrf(principal, csrf_token)
    return principal


MutatingAdmin = Annotated[AdminPrincipal, Depends(csrf_protected)]
