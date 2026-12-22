from datetime import timedelta

import pytest

from app.domain.accounts import AuditAction
from app.services.auth import (
    AuthService,
    CsrfTokenError,
    InvalidCredentialsError,
    NotAuthenticatedError,
)
from tests.fakes.auth import CTX, EMAIL, PASSWORD, Harness


@pytest.fixture
def h() -> Harness:
    return Harness()


def test_login_issues_session_and_audits(h: Harness) -> None:
    issued = h.login(email="  Admin@Example.com ")

    assert issued.token and issued.csrf_token and issued.token != issued.csrf_token
    assert issued.expires_at == h.clock.now() + timedelta(hours=8)
    [stored] = h.sessions.sessions
    assert issued.token not in (stored.token_hash, stored.csrf_token_hash)
    assert h.audit.actions == [AuditAction.LOGIN_SUCCEEDED]
    assert h.tx.commits == 1


@pytest.mark.parametrize(
    ("email", "password", "code"),
    [
        ("nobody@example.com", PASSWORD, None),
        (EMAIL, "wrong password!!", None),
        (EMAIL, PASSWORD, "000000"),
        (EMAIL, PASSWORD, "garbage"),
    ],
)
def test_any_wrong_factor_fails_with_the_same_error(
    h: Harness, email: str, password: str, code: str | None
) -> None:
    with pytest.raises(InvalidCredentialsError) as error:
        h.login(email, password, code)

    assert error.value.message == InvalidCredentialsError.default_message
    assert h.sessions.sessions == []
    assert h.audit.actions == [AuditAction.LOGIN_FAILED]
    assert h.tx.commits == 1


def test_inactive_admin_cannot_log_in(h: Harness) -> None:
    h.users.users[0].is_active = False

    with pytest.raises(InvalidCredentialsError):
        h.login()


def test_totp_code_cannot_be_replayed(h: Harness) -> None:
    code = h.totp.code_for("SECRET")
    h.login(code=code)

    with pytest.raises(InvalidCredentialsError):
        h.login(code=code)


def test_next_totp_step_is_accepted_after_login(h: Harness) -> None:
    h.login()
    h.clock.advance(timedelta(seconds=30))

    assert h.login().token


def test_authenticate_returns_principal(h: Harness) -> None:
    issued = h.login()

    principal = h.service.authenticate(issued.token)

    assert principal.email == EMAIL
    h.service.verify_csrf(principal, issued.csrf_token)


@pytest.mark.parametrize("token", [None, "", "not-a-session"])
def test_authenticate_rejects_missing_or_unknown_token(h: Harness, token: str | None) -> None:
    with pytest.raises(NotAuthenticatedError):
        h.service.authenticate(token)


def test_expired_session_is_rejected(h: Harness) -> None:
    issued = h.login()
    h.clock.advance(timedelta(hours=8))

    with pytest.raises(NotAuthenticatedError):
        h.service.authenticate(issued.token)


def test_session_of_deactivated_admin_is_rejected(h: Harness) -> None:
    issued = h.login()
    h.users.users[0].is_active = False

    with pytest.raises(NotAuthenticatedError):
        h.service.authenticate(issued.token)


@pytest.mark.parametrize("csrf", [None, "", "forged"])
def test_csrf_must_match_session(h: Harness, csrf: str | None) -> None:
    principal = h.service.authenticate(h.login().token)

    with pytest.raises(CsrfTokenError):
        AuthService.verify_csrf(principal, csrf)


def test_logout_revokes_session(h: Harness) -> None:
    issued = h.login()
    principal = h.service.authenticate(issued.token)

    h.service.logout(principal, CTX)

    with pytest.raises(NotAuthenticatedError):
        h.service.authenticate(issued.token)
    assert h.audit.actions[-1] == AuditAction.LOGOUT
