from fastapi import APIRouter, Request, Response, status

from app.api.admin_auth import (
    CurrentAdmin,
    MutatingAdmin,
    RequestContextDep,
    clear_session_cookies,
    set_session_cookies,
)
from app.api.deps import AuthServiceDep
from app.api.rate_limit import limiter
from app.core.config import get_settings
from app.schemas.admin_auth import AdminMeOut, LoginIn, LoginOut
from app.schemas.errors import ErrorResponse

router = APIRouter(prefix="/auth", tags=["admin-auth"])


def _login_limit() -> str:
    return get_settings().login_rate_limit


@router.post("/login", responses={401: {"model": ErrorResponse}, 429: {"model": ErrorResponse}})
@limiter.limit(_login_limit)
def login(
    request: Request,
    response: Response,
    body: LoginIn,
    service: AuthServiceDep,
    ctx: RequestContextDep,
) -> LoginOut:
    issued = service.login(body.email, body.password, body.totp_code, ctx)
    set_session_cookies(response, issued, service.now())
    return LoginOut(csrf_token=issued.csrf_token, expires_at=issued.expires_at)


@router.get("/me", responses={401: {"model": ErrorResponse}})
def me(admin: CurrentAdmin) -> AdminMeOut:
    return AdminMeOut(email=admin.email)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response, admin: MutatingAdmin, service: AuthServiceDep, ctx: RequestContextDep
) -> None:
    service.logout(admin, ctx)
    clear_session_cookies(response)
