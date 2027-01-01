from datetime import UTC, date, datetime

import pytest

from app.domain.accounts import AuditAction
from app.domain.content import EntityType
from app.domain.knowledge import DenyTerm, FindingReason, KnowledgeKind, KnowledgeStatus
from app.domain.locale import Locale
from app.models import KnowledgeDenyTerm, KnowledgeEntry
from app.repositories.content import DuplicateContentError
from app.services.auth import AdminPrincipal
from app.services.knowledge import (
    DenyListService,
    DenyTermNotFoundError,
    EmptyDenyTermError,
    KnowledgeBlockedError,
    KnowledgeDependencies,
    KnowledgeNotFoundError,
    KnowledgePublishingService,
)
from app.services.knowledge_cases import PublishedCases
from app.services.localization import ContentLocalizer
from tests.fakes import factories
from tests.fakes.admin import FakeAuditTrail, FakeTransaction
from tests.fakes.content import FakeContentReader, FakeContentStore, FakeTranslationReader

ADMIN = AdminPrincipal(user_id=1, email="a@b.c", session_id=1, csrf_token_hash="x")
NOW = datetime(2026, 12, 31, 12, tzinfo=UTC)
TEXTS = {
    "title": "How to deploy without dropping requests?",
    "setting": "a delivery platform",
    "role": "implementation",
    "problem": "Pods stopped while requests were in flight.",
    "approach": "Handle SIGTERM, drain, then stop.",
    "result": "Deploys finish what is in flight.",
}


class Harness:
    def __init__(self) -> None:
        self.entries: FakeContentStore[KnowledgeEntry] = FakeContentStore()
        self.translations = FakeTranslationReader()
        self.terms: FakeContentStore[KnowledgeDenyTerm] = FakeContentStore(unique=lambda t: t.term)
        self.audit = FakeAuditTrail()
        self.tx = FakeTransaction()
        self.service = KnowledgePublishingService(
            KnowledgeDependencies(
                self.entries, self.translations, self.terms, self.audit, self.tx, lambda: NOW
            )
        )
        self.deny_list = DenyListService(self.terms, self.audit, self.tx)

    def entry(self, **texts: str) -> KnowledgeEntry:
        entry = KnowledgeEntry(
            slug=f"case-{len(self.entries.items) + 1}",
            kind=KnowledgeKind.PROBLEM_SOLVED,
            status=KnowledgeStatus.DRAFT,
            start_date=date(2026, 4, 1),
            technologies=["Kubernetes"],
            techniques=["graceful-shutdown"],
        )
        self.entries.add(entry)
        for locale in Locale:
            self.translations.add(EntityType.KNOWLEDGE, entry.id, locale, **{**TEXTS, **texts})
        return entry


@pytest.fixture
def h() -> Harness:
    return Harness()


def test_publishing_a_clean_entry_records_when_and_who(h: Harness) -> None:
    entry = h.entry()

    review = h.service.publish(entry.id, ADMIN)

    assert review.visible
    assert entry.status is KnowledgeStatus.PUBLISHED
    assert entry.published_at == NOW
    assert h.audit.actions == [AuditAction.KNOWLEDGE_PUBLISHED]
    assert h.tx.commits == 1


def test_publishing_is_refused_with_every_finding(h: Harness) -> None:
    h.deny_list.add("Acme", False, None, ADMIN)
    entry = h.entry(context="Built for Acme.", lesson="[preencher]")

    with pytest.raises(KnowledgeBlockedError) as error:
        h.service.publish(entry.id, ADMIN)

    findings = error.value.details["findings"]
    assert {(f["field"], f["reason"]) for f in findings} == {
        ("context", FindingReason.DENIED_TERM.value),
        ("lesson", FindingReason.PLACEHOLDER.value),
    }
    assert entry.status is KnowledgeStatus.DRAFT


def test_a_term_added_after_publishing_hides_the_entry_at_once(h: Harness) -> None:
    entry = h.entry(context="Built for Acme.")
    h.service.publish(entry.id, ADMIN)
    assert h.service.visible() == [entry]

    h.deny_list.add("acme", False, None, ADMIN)

    assert h.service.visible() == []
    assert entry.status is KnowledgeStatus.PUBLISHED
    assert not h.service.review(entry.id).visible


def test_drafts_are_never_visible(h: Harness) -> None:
    h.entry()

    assert h.service.visible() == []


def test_unpublishing_returns_the_entry_to_draft(h: Harness) -> None:
    entry = h.entry()
    h.service.publish(entry.id, ADMIN)

    review = h.service.unpublish(entry.id, ADMIN)

    assert review.status is KnowledgeStatus.DRAFT
    assert entry.published_at is None
    assert h.audit.actions[-1] == AuditAction.KNOWLEDGE_UNPUBLISHED


def test_reviews_cover_every_entry(h: Harness) -> None:
    clean, incomplete = h.entry(), h.entry(result="")

    reviews = {r.entry_id: r for r in h.service.reviews()}

    assert reviews[clean.id].findings == []
    assert {f.locale for f in reviews[incomplete.id].findings} == {Locale.PT, Locale.EN}


def test_unknown_entry(h: Harness) -> None:
    with pytest.raises(KnowledgeNotFoundError):
        h.service.publish(99, ADMIN)


def test_deny_terms_are_trimmed_sorted_and_audited_without_their_text(h: Harness) -> None:
    h.deny_list.add("  Zeta  ", True, "  client  ", ADMIN)
    h.deny_list.add("alpha", False, "", ADMIN)

    terms = h.deny_list.list()

    assert [(t.term, t.match_case, t.note) for t in terms] == [
        ("alpha", False, None),
        ("Zeta", True, "client"),
    ]
    assert h.audit.actions == [AuditAction.DENY_TERM_ADDED] * 2
    assert all(not e.details for e in h.audit.entries)


def test_deny_term_rules(h: Harness) -> None:
    with pytest.raises(EmptyDenyTermError):
        h.deny_list.add("   ", False, None, ADMIN)
    h.deny_list.add("Acme", False, None, ADMIN)
    with pytest.raises(DuplicateContentError):
        h.deny_list.add("Acme", False, None, ADMIN)


def test_removing_a_deny_term(h: Harness) -> None:
    term = h.deny_list.add("Acme", False, None, ADMIN)

    h.deny_list.remove(term.id, ADMIN)

    assert h.deny_list.list() == []
    assert h.audit.actions[-1] == AuditAction.DENY_TERM_REMOVED
    with pytest.raises(DenyTermNotFoundError):
        h.deny_list.remove(term.id, ADMIN)


def published_cases(h: Harness) -> PublishedCases:
    experiences = FakeContentReader([factories.experience(id=4, company="Acme")])
    return PublishedCases(h.service, experiences, ContentLocalizer(h.translations))


def test_published_cases_are_localized_and_generic_unless_linked(h: Harness) -> None:
    generic = h.entry()
    linked = h.entry()
    linked.experience_id = 4
    h.entry()  # a draft
    for entry in (generic, linked):
        h.service.publish(entry.id, ADMIN)

    cases = published_cases(h).cases(Locale.EN)

    assert [(c.slug, c.place) for c in cases] == [(generic.slug, None), (linked.slug, "Acme")]
    assert cases[0].title == TEXTS["title"]
    assert cases[0].setting == "a delivery platform"
    assert cases[0].techniques == ["graceful-shutdown"]


def test_a_case_hidden_by_a_new_term_leaves_the_published_cases(h: Harness) -> None:
    entry = h.entry(setting="the Acme platform")
    h.service.publish(entry.id, ADMIN)
    h.deny_list.add("Acme", False, None, ADMIN)

    assert published_cases(h).cases(Locale.EN) == []


def test_the_chat_reads_deny_terms_without_notes(h: Harness) -> None:
    h.deny_list.add("Acme", True, "a client", ADMIN)

    assert h.deny_list.terms() == [DenyTerm("Acme", match_case=True)]
