from datetime import timedelta

from app.models import AdminUser
from app.services.auth import AuthDependencies, AuthService, IssuedSession, RequestContext
from tests.fakes.admin import (
    FakeAdminSessionStore,
    FakeAdminUserStore,
    FakeAuditTrail,
    FakeCipher,
    FakeClock,
    FakeHasher,
    FakeTotp,
    FakeTransaction,
)

CTX = RequestContext(ip="203.0.113.7", user_agent="pytest")
EMAIL = "admin@example.com"
PASSWORD = "correct horse battery"


class Harness:
    def __init__(self) -> None:
        self.clock = FakeClock()
        self.totp = FakeTotp(self.clock)
        self.users = FakeAdminUserStore()
        self.sessions = FakeAdminSessionStore()
        self.audit = FakeAuditTrail()
        self.tx = FakeTransaction()
        self.users.add(
            AdminUser(
                email=EMAIL,
                password_hash=FakeHasher().hash(PASSWORD),
                totp_secret_encrypted=FakeCipher().encrypt("SECRET"),
                is_active=True,
                last_totp_step=None,
            )
        )
        deps = AuthDependencies(
            users=self.users,
            sessions=self.sessions,
            audit=self.audit,
            transaction=self.tx,
            hasher=FakeHasher(),
            cipher=FakeCipher(),
            totp=self.totp,
            clock=self.clock,
        )
        self.service = AuthService(deps, session_ttl=timedelta(hours=8), dummy_hash="hashed:x")

    def login(
        self, email: str = EMAIL, password: str = PASSWORD, code: str | None = None
    ) -> IssuedSession:
        return self.service.login(email, password, code or self.totp.code_for("SECRET"), CTX)
