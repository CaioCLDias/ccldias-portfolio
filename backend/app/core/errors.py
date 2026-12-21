"""Domain error hierarchy.

Services raise these errors; they know nothing about HTTP. The API layer maps each class to a
status code in one place (``app.api.error_handlers``). Every error carries a stable ``code``
that clients can rely on, and an optional ``details`` mapping with safe, non-sensitive context.
"""

from collections.abc import Mapping
from typing import Any, ClassVar


class DomainError(Exception):
    code: ClassVar[str] = "domain_error"
    default_message: ClassVar[str] = "The request could not be completed."

    def __init__(self, message: str | None = None, *, details: Mapping[str, Any] | None = None):
        self.message = message or self.default_message
        self.details: Mapping[str, Any] = dict(details or {})
        super().__init__(self.message)


class NotFoundError(DomainError):
    code = "not_found"
    default_message = "The requested resource was not found."


class ConflictError(DomainError):
    code = "conflict"
    default_message = "The request conflicts with the current state of the resource."


class BusinessRuleViolationError(DomainError):
    code = "business_rule_violation"
    default_message = "The request violates a business rule."


class AuthenticationError(DomainError):
    code = "authentication_failed"
    default_message = "Authentication is required or has failed."


class PermissionDeniedError(DomainError):
    code = "permission_denied"
    default_message = "You do not have permission to perform this action."


class RateLimitExceededError(DomainError):
    code = "rate_limited"
    default_message = "Too many requests. Please try again later."


class ExternalServiceError(DomainError):
    code = "external_service_error"
    default_message = "An external service failed to respond."


class ServiceUnavailableError(DomainError):
    code = "service_unavailable"
    default_message = "The service is temporarily unavailable."
