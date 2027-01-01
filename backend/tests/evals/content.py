"""Portfolio content for evals: the legacy seed (no database needed) or a live database."""

from collections.abc import Sequence
from datetime import date
from typing import Any

from app.cli import DEFAULT_LEGACY_DIR, load_legacy_items
from app.domain.content import EntityType
from app.domain.knowledge import KnowledgeKind
from app.domain.locale import Locale
from app.schemas.content import (
    CaseOut,
    EducationOut,
    ExperienceOut,
    ProfileOut,
    ProjectOut,
    ResumeOut,
)
from app.services.legacy_import import ProfileSeed, SeedItem

PROFILE = ProfileSeed(
    full_name="Caio Dias",
    email="contact@example.com",
    headline="Engenheiro de Software Backend",
    github_url="https://github.com/CaioCLDias",
    linkedin_url="https://www.linkedin.com/in/caio-cesar-lorenzon-dias/",
)


def seed_resume(locale: Locale) -> ResumeOut:
    """The seed is written in Portuguese, so both locales get the same texts."""
    items = load_legacy_items(DEFAULT_LEGACY_DIR, PROFILE)
    return ResumeOut(
        locale=locale,
        profile=[_profile(i) for i in _of(items, EntityType.PROFILE)][0],
        experiences=[_experience(i) for i in _of(items, EntityType.EXPERIENCE)],
        projects=[_project(i) for i in _of(items, EntityType.PROJECT)],
        education=[_education(i) for i in _of(items, EntityType.EDUCATION)],
        certifications=[],
        skills=[],
    )


def _of(items: Sequence[SeedItem], entity_type: EntityType) -> list[SeedItem]:
    return [item for item in items if item.entity_type is entity_type]


def _values(item: SeedItem, *texts: str) -> dict[str, Any]:
    fields = {k: v for k, v in item.fields.items() if k != "sort_order"}
    return fields | {name: item.texts.get(name, "") for name in texts}


def _profile(item: SeedItem) -> ProfileOut:
    return ProfileOut(**_values(item, "headline", "summary", "about"))


def _experience(item: SeedItem) -> ExperienceOut:
    end: date | None = item.fields["end_date"]
    return ExperienceOut(**_values(item, "title", "summary", "description"), current=end is None)


def _project(item: SeedItem) -> ProjectOut:
    return ProjectOut(**_values(item, "description", "details"))


def _education(item: SeedItem) -> EducationOut:
    return EducationOut(**_values(item, "title", "description"))


SAMPLE_CASES = [
    CaseOut(
        slug="graceful-deploys",
        kind=KnowledgeKind.PROBLEM_SOLVED,
        title="How to deploy without dropping requests?",
        setting="a PHP API on Kubernetes",
        place=None,
        start_date=date(2026, 4, 1),
        end_date=None,
        role="Implemented the container shutdown handling and tuned the probes.",
        context="Rolling deploys ran several times a day.",
        problem="Pods were stopped while requests were still in flight, so deploys broke them.",
        approach=(
            "Handled the termination signal: the container marks itself as stopping, keeps "
            "serving during a drain period and only then stops the PHP-FPM and Nginx processes. "
            "Readiness and liveness checks were split."
        ),
        result="Deploys finish the requests in flight before a pod stops.",
        lesson="Readiness and liveness answer different questions.",
        technologies=["Kubernetes", "PHP-FPM", "Nginx", "Docker"],
        techniques=["graceful-shutdown", "connection-draining", "health-checks"],
    ),
    CaseOut(
        slug="payment-timeouts",
        kind=KnowledgeKind.PROBLEM_SOLVED,
        title="What to do when a payment is sent and the provider does not answer?",
        setting="a financial ERP integrating a banking provider",
        place=None,
        start_date=date(2025, 9, 1),
        end_date=date(2025, 12, 1),
        role="Designed and implemented the payment flow.",
        context="Bill payments went through a provider's new API.",
        problem="A timeout left the payment's state unknown, and a retry could pay twice.",
        approach=(
            "Recorded the attempt before calling the provider, called it once, and treated a "
            "timeout as pending: a reconciliation job asks the provider for the final state."
        ),
        result="A timeout no longer causes a duplicate payment or a lost record.",
        lesson="An unknown result is a state of its own, not a failure.",
        technologies=["Node.js", "TypeScript", "PostgreSQL"],
        techniques=["idempotency", "reconciliation", "timeouts"],
    ),
]


def seed_cases(locale: Locale) -> list[CaseOut]:
    """Fictional, generic cases: they test how the chat uses cases, not real content."""
    return list(SAMPLE_CASES)
