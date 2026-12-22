import pytest

from app.domain.accounts import AuditAction, InvalidEmailError, WeakPasswordError
from app.services.admin_accounts import AdminAccountService, AdminAlreadyExistsError
from tests.fakes.admin import (
    FakeAdminUserStore,
    FakeAuditTrail,
    FakeCipher,
    FakeClock,
    FakeHasher,
    FakeTotp,
    FakeTransaction,
)


@pytest.fixture
def users() -> FakeAdminUserStore:
    return FakeAdminUserStore()


@pytest.fixture
def audit() -> FakeAuditTrail:
    return FakeAuditTrail()


@pytest.fixture
def service(users: FakeAdminUserStore, audit: FakeAuditTrail) -> AdminAccountService:
    return AdminAccountService(
        users, audit, FakeTransaction(), FakeHasher(), FakeCipher(), FakeTotp(FakeClock())
    )


def test_creates_admin_with_hashed_password_and_encrypted_totp(
    service: AdminAccountService, users: FakeAdminUserStore, audit: FakeAuditTrail
) -> None:
    created = service.create_admin(" Caio@Example.com ", "a long enough password")

    [user] = users.users
    assert user.email == created.email == "caio@example.com"
    assert user.password_hash == "hashed:a long enough password"
    assert user.totp_secret_encrypted == "enc:SECRET"
    assert created.totp_provisioning_uri.startswith("otpauth://totp/")
    assert audit.actions == [AuditAction.ADMIN_CREATED]


def test_rejects_weak_password(service: AdminAccountService) -> None:
    with pytest.raises(WeakPasswordError):
        service.create_admin("caio@example.com", "short")


def test_rejects_invalid_email(service: AdminAccountService) -> None:
    with pytest.raises(InvalidEmailError):
        service.create_admin("not-an-email", "a long enough password")


def test_rejects_duplicate_email(service: AdminAccountService) -> None:
    service.create_admin("caio@example.com", "a long enough password")

    with pytest.raises(AdminAlreadyExistsError):
        service.create_admin("CAIO@example.com", "another long password")
