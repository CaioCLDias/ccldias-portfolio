from dataclasses import dataclass

from app.core.errors import ConflictError
from app.domain.accounts import AuditAction, ensure_strong_password, validated_email
from app.models import AdminUser, AuditLog
from app.repositories.admin import AdminUserStore, AuditTrail
from app.services.ports import PasswordHasher, SecretCipher, Totp, Transaction

TOTP_ISSUER = "ccldias.com admin"


class AdminAlreadyExistsError(ConflictError):
    code = "admin_already_exists"
    default_message = "An admin with this e-mail already exists."


@dataclass(frozen=True, slots=True)
class CreatedAdmin:
    email: str
    totp_provisioning_uri: str


class AdminAccountService:
    def __init__(
        self,
        users: AdminUserStore,
        audit: AuditTrail,
        transaction: Transaction,
        hasher: PasswordHasher,
        cipher: SecretCipher,
        totp: Totp,
    ) -> None:
        self._users = users
        self._audit = audit
        self._transaction = transaction
        self._hasher = hasher
        self._cipher = cipher
        self._totp = totp

    def create_admin(self, email: str, password: str) -> CreatedAdmin:
        normalized = validated_email(email)
        ensure_strong_password(password)
        if self._users.get_by_email(normalized) is not None:
            raise AdminAlreadyExistsError()

        secret = self._totp.new_secret()
        user = AdminUser(
            email=normalized,
            password_hash=self._hasher.hash(password),
            totp_secret_encrypted=self._cipher.encrypt(secret),
            is_active=True,
        )
        self._users.add(user)
        self._audit.record(AuditLog(action=AuditAction.ADMIN_CREATED, admin_user_id=user.id))
        self._transaction.commit()
        return CreatedAdmin(
            normalized, self._totp.provisioning_uri(secret, normalized, TOTP_ISSUER)
        )
