"""Publishing knowledge entries and keeping the deny list that guards them."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from app.core.errors import BusinessRuleViolationError, NotFoundError
from app.domain.accounts import AuditAction
from app.domain.content import EntityType
from app.domain.knowledge import DenyTerm, Finding, KnowledgeDraft, KnowledgeStatus
from app.domain.locale import Locale
from app.models import AuditLog, KnowledgeDenyTerm, KnowledgeEntry
from app.repositories.admin import AuditTrail
from app.repositories.content import ContentStore
from app.repositories.translations import TranslationReader
from app.services.auth import AdminPrincipal
from app.services.knowledge_gate import PublicationGate
from app.services.ports import Transaction

DENY_TERM_ENTITY = "knowledge_deny_term"


class KnowledgeNotFoundError(NotFoundError):
    code = "knowledge_not_found"
    default_message = "Knowledge entry not found."


class KnowledgeBlockedError(BusinessRuleViolationError):
    code = "knowledge_blocked"
    default_message = "The entry cannot be published until every finding is fixed."


class DenyTermNotFoundError(NotFoundError):
    code = "deny_term_not_found"
    default_message = "Deny term not found."


class EmptyDenyTermError(BusinessRuleViolationError):
    code = "empty_deny_term"
    default_message = "A deny term cannot be empty."


class DenyTermStore(Protocol):
    def list_all(self) -> Sequence[KnowledgeDenyTerm]: ...
    def get(self, term_id: int) -> KnowledgeDenyTerm | None: ...
    def add(self, term: KnowledgeDenyTerm) -> None: ...
    def delete(self, term: KnowledgeDenyTerm) -> None: ...


@dataclass(frozen=True, slots=True)
class PublicationReview:
    entry_id: int
    status: KnowledgeStatus
    findings: list[Finding]

    @property
    def visible(self) -> bool:
        """What visitors see: published and still clean right now."""
        return self.status is KnowledgeStatus.PUBLISHED and not self.findings


@dataclass(frozen=True, slots=True)
class KnowledgeDependencies:
    entries: ContentStore[KnowledgeEntry]
    translations: TranslationReader
    deny_terms: DenyTermStore
    audit: AuditTrail
    transaction: Transaction
    now: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))


class KnowledgePublishingService:
    """Publishes an entry only when the gate finds nothing, and checks again on every read."""

    def __init__(self, deps: KnowledgeDependencies) -> None:
        self._d = deps

    def reviews(self) -> list[PublicationReview]:
        return self._review_all(self._d.entries.list_all())

    def review(self, entry_id: int) -> PublicationReview:
        return self._review_all([self._require(entry_id)])[0]

    def publish(self, entry_id: int, admin: AdminPrincipal) -> PublicationReview:
        entry = self._require(entry_id)
        review = self._review_all([entry])[0]
        if review.findings:
            raise KnowledgeBlockedError(
                details={"findings": [_finding_details(f) for f in review.findings]}
            )
        return self._set_status(entry, KnowledgeStatus.PUBLISHED, admin)

    def unpublish(self, entry_id: int, admin: AdminPrincipal) -> PublicationReview:
        return self._set_status(self._require(entry_id), KnowledgeStatus.DRAFT, admin)

    def visible(self) -> list[KnowledgeEntry]:
        """Entries visitors may see. A deny term added after publishing hides an entry at once."""
        entries = list(self._d.entries.list_all())
        reviews = self._review_all(entries)
        return [entry for entry, review in zip(entries, reviews, strict=True) if review.visible]

    def _set_status(
        self, entry: KnowledgeEntry, status: KnowledgeStatus, admin: AdminPrincipal
    ) -> PublicationReview:
        entry.status = status
        entry.published_at = self._d.now() if status is KnowledgeStatus.PUBLISHED else None
        self._d.entries.save(entry)
        action = (
            AuditAction.KNOWLEDGE_PUBLISHED
            if status is KnowledgeStatus.PUBLISHED
            else AuditAction.KNOWLEDGE_UNPUBLISHED
        )
        self._d.audit.record(
            AuditLog(
                action=action,
                admin_user_id=admin.user_id,
                entity_type=EntityType.KNOWLEDGE,
                entity_id=entry.id,
            )
        )
        self._d.transaction.commit()
        return self.review(entry.id)

    def _review_all(self, entries: Sequence[KnowledgeEntry]) -> list[PublicationReview]:
        gate = PublicationGate(
            [DenyTerm(t.term, t.match_case) for t in self._d.deny_terms.list_all()], list(Locale)
        )
        texts = self._texts([e.id for e in entries])
        return [
            PublicationReview(
                entry.id,
                entry.status,
                gate.check(
                    KnowledgeDraft(
                        texts.get(entry.id, {}),
                        tuple(entry.technologies),
                        tuple(entry.techniques),
                    )
                ),
            )
            for entry in entries
        ]

    def _texts(self, entry_ids: Sequence[int]) -> dict[int, dict[Locale, dict[str, str]]]:
        texts: dict[int, dict[Locale, dict[str, str]]] = {}
        for text in self._d.translations.find(EntityType.KNOWLEDGE, entry_ids, list(Locale)):
            texts.setdefault(text.entity_id, {}).setdefault(text.locale, {})[text.field] = (
                text.value
            )
        return texts

    def _require(self, entry_id: int) -> KnowledgeEntry:
        entry = self._d.entries.get(entry_id)
        if entry is None:
            raise KnowledgeNotFoundError(details={"id": entry_id})
        return entry


class DenyListService:
    def __init__(self, terms: DenyTermStore, audit: AuditTrail, transaction: Transaction) -> None:
        self._terms = terms
        self._audit = audit
        self._transaction = transaction

    def terms(self) -> list[DenyTerm]:
        """The terms to look for, without the admin's notes."""
        return [DenyTerm(t.term, t.match_case) for t in self._terms.list_all()]

    def list(self) -> list[KnowledgeDenyTerm]:
        return sorted(self._terms.list_all(), key=lambda t: t.term.casefold())

    def add(
        self, term: str, match_case: bool, note: str | None, admin: AdminPrincipal
    ) -> KnowledgeDenyTerm:
        cleaned = term.strip()
        if not cleaned:
            raise EmptyDenyTermError()
        entry = KnowledgeDenyTerm(
            term=cleaned, match_case=match_case, note=(note or "").strip() or None
        )
        self._terms.add(entry)
        self._record(AuditAction.DENY_TERM_ADDED, entry.id, admin)
        self._transaction.commit()
        return entry

    def remove(self, term_id: int, admin: AdminPrincipal) -> None:
        entry = self._terms.get(term_id)
        if entry is None:
            raise DenyTermNotFoundError(details={"id": term_id})
        self._terms.delete(entry)
        self._record(AuditAction.DENY_TERM_REMOVED, term_id, admin)
        self._transaction.commit()

    def _record(self, action: AuditAction, term_id: int, admin: AdminPrincipal) -> None:
        """The term itself stays out of the audit log: only its id is recorded."""
        self._audit.record(
            AuditLog(
                action=action,
                admin_user_id=admin.user_id,
                entity_type=DENY_TERM_ENTITY,
                entity_id=term_id,
            )
        )


def _finding_details(finding: Finding) -> dict[str, str | None]:
    return {
        "field": finding.field,
        "reason": finding.reason.value,
        "locale": finding.locale.value if finding.locale else None,
        "match": finding.match,
    }
