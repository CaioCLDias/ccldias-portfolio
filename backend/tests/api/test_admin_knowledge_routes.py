from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.admin_auth import CSRF_HEADER
from app.api.deps import get_auth_service, get_deny_list_service, get_knowledge_publishing_service
from app.domain.content import EntityType
from app.domain.knowledge import KnowledgeKind, KnowledgeStatus
from app.domain.locale import Locale
from app.models import KnowledgeDenyTerm, KnowledgeEntry
from app.services.knowledge import (
    DenyListService,
    KnowledgeDependencies,
    KnowledgePublishingService,
)
from tests.fakes.admin import FakeAuditTrail, FakeTransaction
from tests.fakes.auth import EMAIL, PASSWORD, Harness
from tests.fakes.content import FakeContentStore, FakeTranslationReader

TEXTS = {
    "title": "How to deploy without dropping requests?",
    "setting": "a delivery platform",
    "role": "implementation",
    "problem": "Pods stopped with requests in flight.",
    "approach": "Handle SIGTERM and drain first.",
    "result": "Deploys finish what is in flight.",
}


class Backend:
    def __init__(self) -> None:
        self.auth = Harness()
        self.entries: FakeContentStore[KnowledgeEntry] = FakeContentStore()
        self.translations = FakeTranslationReader()
        self.terms: FakeContentStore[KnowledgeDenyTerm] = FakeContentStore(unique=lambda t: t.term)

    def publishing(self) -> KnowledgePublishingService:
        return KnowledgePublishingService(
            KnowledgeDependencies(
                self.entries, self.translations, self.terms, FakeAuditTrail(), FakeTransaction()
            )
        )

    def deny_list(self) -> DenyListService:
        return DenyListService(self.terms, FakeAuditTrail(), FakeTransaction())

    def entry(self, **texts: str) -> KnowledgeEntry:
        entry = KnowledgeEntry(
            slug="graceful-deploys",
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
def backend(app: FastAPI) -> Backend:
    b = Backend()
    app.dependency_overrides[get_auth_service] = lambda: b.auth.service
    app.dependency_overrides[get_knowledge_publishing_service] = b.publishing
    app.dependency_overrides[get_deny_list_service] = b.deny_list
    return b


@pytest.fixture
def csrf(client: TestClient, backend: Backend) -> dict[str, str]:
    response = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": EMAIL,
            "password": PASSWORD,
            "totp_code": backend.auth.totp.code_for("SECRET"),
        },
    )
    return {CSRF_HEADER: response.json()["csrf_token"]}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/admin/knowledge-reviews"),
        ("GET", "/api/v1/admin/knowledge/1/review"),
        ("POST", "/api/v1/admin/knowledge/1/publish"),
        ("POST", "/api/v1/admin/knowledge/1/unpublish"),
        ("GET", "/api/v1/admin/knowledge-deny-terms"),
        ("POST", "/api/v1/admin/knowledge-deny-terms"),
        ("DELETE", "/api/v1/admin/knowledge-deny-terms/1"),
    ],
)
def test_every_route_requires_a_session(
    client: TestClient, backend: Backend, method: str, path: str
) -> None:
    assert client.request(method, path).status_code == 401


def test_mutations_require_csrf(client: TestClient, backend: Backend, csrf: dict[str, str]) -> None:
    backend.entry()

    assert client.post("/api/v1/admin/knowledge/1/publish").status_code == 403
    assert client.post("/api/v1/admin/knowledge-deny-terms", json={"term": "x"}).status_code == 403


def test_publish_and_unpublish(client: TestClient, backend: Backend, csrf: dict[str, str]) -> None:
    backend.entry()

    published = client.post("/api/v1/admin/knowledge/1/publish", headers=csrf)
    unpublished = client.post("/api/v1/admin/knowledge/1/unpublish", headers=csrf)

    assert published.status_code == 200
    assert published.json() == {
        "entry_id": 1,
        "status": "published",
        "visible": True,
        "findings": [],
    }
    assert unpublished.json()["status"] == "draft"


def test_blocked_publication_lists_the_findings(
    client: TestClient, backend: Backend, csrf: dict[str, str]
) -> None:
    backend.entry(context="Shipped for Acme.")
    client.post("/api/v1/admin/knowledge-deny-terms", json={"term": "Acme"}, headers=csrf)

    response = client.post("/api/v1/admin/knowledge/1/publish", headers=csrf)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "knowledge_blocked"
    assert {"field": "context", "reason": "denied_term", "locale": "pt", "match": "Acme"} in error[
        "details"
    ]["findings"]


def test_reviews_show_findings_per_entry(
    client: TestClient, backend: Backend, csrf: dict[str, str]
) -> None:
    backend.entry(result="")

    reviews = client.get("/api/v1/admin/knowledge-reviews").json()
    single = client.get("/api/v1/admin/knowledge/1/review").json()

    assert reviews == [single]
    assert {(f["field"], f["reason"], f["locale"]) for f in single["findings"]} == {
        ("result", "missing", "pt"),
        ("result", "missing", "en"),
    }


def test_unknown_entry_is_404(client: TestClient, backend: Backend, csrf: dict[str, str]) -> None:
    response = client.post("/api/v1/admin/knowledge/9/publish", headers=csrf)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "knowledge_not_found"


def test_deny_term_crud(client: TestClient, backend: Backend, csrf: dict[str, str]) -> None:
    created = client.post(
        "/api/v1/admin/knowledge-deny-terms",
        json={"term": " Acme ", "match_case": True, "note": "client"},
        headers=csrf,
    )
    duplicate = client.post(
        "/api/v1/admin/knowledge-deny-terms", json={"term": "Acme"}, headers=csrf
    )
    listed = client.get("/api/v1/admin/knowledge-deny-terms").json()
    removed = client.delete("/api/v1/admin/knowledge-deny-terms/1", headers=csrf)

    assert created.status_code == 201
    assert created.json() == {"id": 1, "term": "Acme", "match_case": True, "note": "client"}
    assert duplicate.status_code == 409
    assert listed == [created.json()]
    assert removed.status_code == 204
    assert client.get("/api/v1/admin/knowledge-deny-terms").json() == []


@pytest.mark.parametrize(
    "body",
    [
        {"term": ""},
        {"term": "x" * 121},
        {"term": "ok", "extra": 1},
        {"term": "ok", "note": "n" * 201},
    ],
)
def test_invalid_deny_terms_are_422(
    client: TestClient, backend: Backend, csrf: dict[str, str], body: dict[str, object]
) -> None:
    response = client.post("/api/v1/admin/knowledge-deny-terms", json=body, headers=csrf)

    assert response.status_code == 422
