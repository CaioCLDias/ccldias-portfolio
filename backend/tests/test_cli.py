from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest

from app.cli import ascii_qr, create_admin, purge_chat_questions, read_new_password
from app.services.admin_accounts import AdminAccountService
from tests.fakes.admin import (
    FakeAdminUserStore,
    FakeAuditTrail,
    FakeCipher,
    FakeClock,
    FakeHasher,
    FakeTotp,
    FakeTransaction,
)


def prompts(*answers: str) -> Callable[[str], str]:
    replies = iter(answers)
    return lambda _label: next(replies)


def test_mismatched_passwords_abort() -> None:
    with pytest.raises(SystemExit, match="do not match"):
        read_new_password(prompts("one long password", "another password"))


def test_create_admin_prints_qr(capsys: pytest.CaptureFixture[str]) -> None:
    users = FakeAdminUserStore()
    service = AdminAccountService(
        users,
        FakeAuditTrail(),
        FakeTransaction(),
        FakeHasher(),
        FakeCipher(),
        FakeTotp(FakeClock()),
    )

    created = create_admin(
        service, "caio@example.com", prompts("a long password!", "a long password!")
    )

    output = capsys.readouterr().out
    assert created.email == "caio@example.com"
    assert "Scan this QR code" in output
    assert "a long password!" not in output
    assert len(users.users) == 1


def test_ascii_qr_renders_block_characters() -> None:
    assert len(ascii_qr("otpauth://totp/x?secret=ABC").splitlines()) > 10


class RecordingPurge:
    def __init__(self) -> None:
        self.cutoffs: list[datetime] = []

    def purge_before(self, cutoff: datetime) -> int:
        self.cutoffs.append(cutoff)
        return 3


def test_purge_chat_questions_keeps_the_given_days(capsys: pytest.CaptureFixture[str]) -> None:
    log = RecordingPurge()

    assert purge_chat_questions(log, 30) == 3  # type: ignore[arg-type]

    age = datetime.now(UTC) - log.cutoffs[0]
    assert timedelta(days=30) <= age < timedelta(days=30, minutes=1)
    assert "Deleted 3 chat questions older than 30 days." in capsys.readouterr().out


def test_purge_chat_questions_refuses_zero_days() -> None:
    with pytest.raises(SystemExit):
        purge_chat_questions(RecordingPurge(), 0)  # type: ignore[arg-type]
