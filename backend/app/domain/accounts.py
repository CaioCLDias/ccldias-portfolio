import re
from enum import StrEnum

from app.core.errors import BusinessRuleViolationError

MIN_PASSWORD_LENGTH = 12
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuditAction(StrEnum):
    LOGIN_SUCCEEDED = "login_succeeded"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    ADMIN_CREATED = "admin_created"
    CONTENT_CREATED = "content_created"
    CONTENT_UPDATED = "content_updated"
    CONTENT_DELETED = "content_deleted"
    TRANSLATION_REVIEWED = "translation_reviewed"
    KNOWLEDGE_PUBLISHED = "knowledge_published"
    KNOWLEDGE_UNPUBLISHED = "knowledge_unpublished"
    DENY_TERM_ADDED = "deny_term_added"
    DENY_TERM_REMOVED = "deny_term_removed"


class InvalidEmailError(BusinessRuleViolationError):
    code = "invalid_email"
    default_message = "The e-mail address is not valid."


class WeakPasswordError(BusinessRuleViolationError):
    code = "weak_password"
    default_message = f"The password must have at least {MIN_PASSWORD_LENGTH} characters."


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validated_email(email: str) -> str:
    normalized = normalize_email(email)
    if not _EMAIL_PATTERN.match(normalized):
        raise InvalidEmailError()
    return normalized


def ensure_strong_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH or not password.strip():
        raise WeakPasswordError()
