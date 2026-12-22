"""Small abstractions shared by several services."""

from datetime import UTC, datetime
from typing import Protocol


class Transaction(Protocol):
    def commit(self) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password_hash: str, password: str) -> bool: ...


class SecretCipher(Protocol):
    def encrypt(self, plaintext: str) -> str: ...
    def decrypt(self, ciphertext: str) -> str: ...


class Totp(Protocol):
    def new_secret(self) -> str: ...
    def provisioning_uri(self, secret: str, account: str, issuer: str) -> str: ...
    def matching_step(self, secret: str, code: str, now: datetime) -> int | None: ...
