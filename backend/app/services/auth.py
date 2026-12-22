from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.security import hash_token, new_token, tokens_match
from app.domain.accounts import AuditAction, normalize_email
from app.models import AdminSession, AdminUser, AuditLog
from app.repositories.admin import AdminSessionStore, AdminUserStore, AuditTrail
from app.services.ports import Clock, PasswordHasher, SecretCipher, Totp, Transaction


class InvalidCredentialsError(AuthenticationError):
    code = "invalid_credentials"
    default_message = "Invalid e-mail, password or authentication code."


class NotAuthenticatedError(AuthenticationError):
    code = "not_authenticated"
    default_message = "Sign in to continue."


class CsrfTokenError(PermissionDeniedError):
    code = "csrf_failed"
    default_message = "Missing or invalid CSRF token."


@dataclass(frozen=True, slots=True)
class RequestContext:
    ip: str | None
    user_agent: str | None


@dataclass(frozen=True, slots=True)
class IssuedSession:
    token: str
    csrf_token: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class AdminPrincipal:
    user_id: int
    email: str
    session_id: int
    csrf_token_hash: str


@dataclass(frozen=True, slots=True)
class AuthDependencies:
    users: AdminUserStore
    sessions: AdminSessionStore
    audit: AuditTrail
    transaction: Transaction
    hasher: PasswordHasher
    cipher: SecretCipher
    totp: Totp
    clock: Clock


class AuthService:
    """Admin sign-in with password + TOTP, server-side sessions and CSRF verification."""

    def __init__(self, deps: AuthDependencies, *, session_ttl: timedelta, dummy_hash: str) -> None:
        self._d = deps
        self._session_ttl = session_ttl
        # Verified when the e-mail is unknown, so both paths cost one argon2 check.
        self._dummy_hash = dummy_hash

    def login(self, email: str, password: str, code: str, ctx: RequestContext) -> IssuedSession:
        normalized = normalize_email(email)
        user = self._d.users.get_by_email(normalized)
        now = self._d.clock.now()

        step = self._verified_totp_step(user, password, code, now)
        if user is None or step is None:
            self._audit(AuditAction.LOGIN_FAILED, user, ctx, {"email": normalized})
            self._d.transaction.commit()
            raise InvalidCredentialsError()

        user.last_totp_step = step
        user.last_login_at = now
        issued = IssuedSession(new_token(), new_token(), now + self._session_ttl)
        self._d.sessions.add(
            AdminSession(
                token_hash=hash_token(issued.token),
                csrf_token_hash=hash_token(issued.csrf_token),
                admin_user_id=user.id,
                expires_at=issued.expires_at,
                ip=ctx.ip,
                user_agent=(ctx.user_agent or "")[:255] or None,
            )
        )
        self._audit(AuditAction.LOGIN_SUCCEEDED, user, ctx)
        self._d.transaction.commit()
        return issued

    def now(self) -> datetime:
        return self._d.clock.now()

    def authenticate(self, session_token: str | None) -> AdminPrincipal:
        if not session_token:
            raise NotAuthenticatedError()
        session = self._d.sessions.get_by_token_hash(hash_token(session_token))
        if session is None or session.expires_at <= self._d.clock.now():
            raise NotAuthenticatedError()
        user = self._d.users.get(session.admin_user_id)
        if user is None or not user.is_active:
            raise NotAuthenticatedError()
        return AdminPrincipal(user.id, user.email, session.id, session.csrf_token_hash)

    @staticmethod
    def verify_csrf(principal: AdminPrincipal, csrf_token: str | None) -> None:
        if not csrf_token or not tokens_match(csrf_token, principal.csrf_token_hash):
            raise CsrfTokenError()

    def logout(self, principal: AdminPrincipal, ctx: RequestContext) -> None:
        self._d.sessions.delete(principal.session_id)
        self._d.audit.record(
            AuditLog(action=AuditAction.LOGOUT, admin_user_id=principal.user_id, ip=ctx.ip)
        )
        self._d.transaction.commit()

    def _verified_totp_step(
        self, user: AdminUser | None, password: str, code: str, now: datetime
    ) -> int | None:
        password_ok = self._d.hasher.verify(
            user.password_hash if user else self._dummy_hash, password
        )
        if user is None or not user.is_active or not password_ok:
            return None
        secret = self._d.cipher.decrypt(user.totp_secret_encrypted)
        step = self._d.totp.matching_step(secret, code.strip(), now)
        if step is None:
            return None
        already_used = user.last_totp_step is not None and step <= user.last_totp_step
        return None if already_used else step

    def _audit(
        self,
        action: AuditAction,
        user: AdminUser | None,
        ctx: RequestContext,
        details: dict[str, str] | None = None,
    ) -> None:
        self._d.audit.record(
            AuditLog(
                action=action,
                admin_user_id=user.id if user else None,
                ip=ctx.ip,
                details=details or {},
            )
        )
