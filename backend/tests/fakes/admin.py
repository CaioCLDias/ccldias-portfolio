import zlib
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.models import AdminSession, AdminUser, AuditLog


@dataclass
class FakeAdminUserStore:
    users: list[AdminUser] = field(default_factory=list)

    def get(self, user_id: int) -> AdminUser | None:
        return next((u for u in self.users if u.id == user_id), None)

    def get_by_email(self, email: str) -> AdminUser | None:
        return next((u for u in self.users if u.email == email), None)

    def add(self, user: AdminUser) -> None:
        user.id = len(self.users) + 1
        self.users.append(user)


@dataclass
class FakeAdminSessionStore:
    sessions: list[AdminSession] = field(default_factory=list)

    def add(self, session: AdminSession) -> None:
        session.id = len(self.sessions) + 1
        self.sessions.append(session)

    def get_by_token_hash(self, token_hash: str) -> AdminSession | None:
        return next((s for s in self.sessions if s.token_hash == token_hash), None)

    def delete(self, session_id: int) -> None:
        self.sessions = [s for s in self.sessions if s.id != session_id]


@dataclass
class FakeAuditTrail:
    entries: list[AuditLog] = field(default_factory=list)

    def record(self, entry: AuditLog) -> None:
        self.entries.append(entry)

    @property
    def actions(self) -> list[str]:
        return [str(e.action) for e in self.entries]


@dataclass
class FakeTransaction:
    commits: int = 0

    def commit(self) -> None:
        self.commits += 1


@dataclass
class FakeClock:
    current: datetime = field(default_factory=lambda: datetime(2026, 1, 1, 12, tzinfo=UTC))

    def now(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


class FakeHasher:
    def hash(self, password: str) -> str:
        return f"hashed:{password}"

    def verify(self, password_hash: str, password: str) -> bool:
        return password_hash == f"hashed:{password}"


class FakeCipher:
    def encrypt(self, plaintext: str) -> str:
        return f"enc:{plaintext}"

    def decrypt(self, ciphertext: str) -> str:
        return ciphertext.removeprefix("enc:")


class FakeTotp:
    """Deterministic stand-in for TOTP: 6-digit codes derived from secret and time step."""

    def __init__(self, clock: FakeClock) -> None:
        self._clock = clock

    def new_secret(self) -> str:
        return "SECRET"

    def provisioning_uri(self, secret: str, account: str, issuer: str) -> str:
        return f"otpauth://totp/{issuer}:{account}?secret={secret}"

    def current_step(self) -> int:
        return int(self._clock.now().timestamp()) // 30

    def code_for(self, secret: str, step: int | None = None) -> str:
        step = self.current_step() if step is None else step
        return f"{(zlib.crc32(secret.encode()) + step) % 1_000_000:06d}"

    def matching_step(self, secret: str, code: str, now: datetime) -> int | None:
        current = int(now.timestamp()) // 30
        return next(
            (s for s in (current, current - 1, current + 1) if self.code_for(secret, s) == code),
            None,
        )
