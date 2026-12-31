from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.admin_auth import CSRF_HEADER
from app.api.deps import (
    get_admin_content_dependencies,
    get_auth_service,
    get_translation_review_service,
)
from app.api.v1.admin.content import RESOURCES, ContentResource, get_store_factory
from app.services.admin_content import AdminContentDependencies
from app.services.translation_review import TranslationReviewService
from tests.fakes.admin import FakeAuditTrail, FakeTransaction
from tests.fakes.auth import EMAIL, PASSWORD, Harness
from tests.fakes.content import FakeContentStore, FakeTranslationQueue, FakeTranslationStore

PROJECT = {
    "fields": {"slug": "olla-chat", "name": "Olla Chat", "kind": "personal", "featured": True},
    "locale": "pt",
    "texts": {"description": "Plataforma de chat"},
}


class Backend:
    def __init__(self) -> None:
        self.auth = Harness()
        self.translations = FakeTranslationStore()
        self.queue = FakeTranslationQueue()
        self.stores: dict[str, FakeContentStore[Any]] = {
            r.path: FakeContentStore(unique=lambda e: getattr(e, "slug", id(e))) for r in RESOURCES
        }

    def store_for(self, resource: ContentResource) -> FakeContentStore[Any]:
        return self.stores[resource.path]


@pytest.fixture
def backend(app: FastAPI) -> Backend:
    b = Backend()
    deps = AdminContentDependencies(b.translations, b.queue, FakeAuditTrail(), FakeTransaction())
    app.dependency_overrides[get_auth_service] = lambda: b.auth.service
    app.dependency_overrides[get_store_factory] = lambda: b.store_for
    app.dependency_overrides[get_admin_content_dependencies] = lambda: deps
    app.dependency_overrides[get_translation_review_service] = lambda: TranslationReviewService(
        b.translations, FakeAuditTrail(), FakeTransaction()
    )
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
    assert response.status_code == 200
    return {CSRF_HEADER: response.json()["csrf_token"]}


@pytest.mark.parametrize("resource", [r.path for r in RESOURCES])
def test_every_admin_resource_requires_a_session(
    client: TestClient, backend: Backend, resource: str
) -> None:
    assert client.get(f"/api/v1/admin/{resource}").status_code == 401
    assert client.post(f"/api/v1/admin/{resource}", json={}).status_code == 401
    assert client.delete(f"/api/v1/admin/{resource}/1").status_code == 401


def test_mutation_without_csrf_is_403(
    client: TestClient, backend: Backend, csrf: dict[str, str]
) -> None:
    response = client.post("/api/v1/admin/projects", json=PROJECT)

    assert response.status_code == 403
    assert backend.stores["projects"].items == []


def test_create_project_returns_fields_and_translations(
    client: TestClient, backend: Backend, csrf: dict[str, str]
) -> None:
    response = client.post("/api/v1/admin/projects", json=PROJECT, headers=csrf)

    assert response.status_code == 201
    body = response.json()
    assert body["fields"]["slug"] == "olla-chat"
    assert body["fields"]["technologies"] == []
    [translation] = body["translations"]
    assert translation["field"] == "description" and translation["source"] == "human"
    assert len(backend.queue.jobs) == 1
    assert response.headers["cache-control"] == "no-store"


def test_invalid_fields_are_422(client: TestClient, backend: Backend, csrf: dict[str, str]) -> None:
    bad = {**PROJECT, "fields": {**PROJECT["fields"], "slug": "Not A Slug"}}  # type: ignore[dict-item]

    assert client.post("/api/v1/admin/projects", json=bad, headers=csrf).status_code == 422


def test_unknown_text_field_is_422_with_domain_code(
    client: TestClient, backend: Backend, csrf: dict[str, str]
) -> None:
    bad = {**PROJECT, "texts": {"title": "x"}}

    response = client.post("/api/v1/admin/projects", json=bad, headers=csrf)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unknown_text_field"


def test_end_date_before_start_is_rejected(
    client: TestClient, backend: Backend, csrf: dict[str, str]
) -> None:
    experience = {
        "fields": {"company": "Acme", "start_date": "2024-01-01", "end_date": "2023-01-01"},
        "locale": "pt",
        "texts": {},
    }

    assert (
        client.post("/api/v1/admin/experiences", json=experience, headers=csrf).status_code == 422
    )


def test_duplicate_slug_is_409(client: TestClient, backend: Backend, csrf: dict[str, str]) -> None:
    client.post("/api/v1/admin/projects", json=PROJECT, headers=csrf)

    response = client.post("/api/v1/admin/projects", json=PROJECT, headers=csrf)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_content"


def test_update_get_list_and_delete_flow(
    client: TestClient, backend: Backend, csrf: dict[str, str]
) -> None:
    created = client.post("/api/v1/admin/projects", json=PROJECT, headers=csrf).json()
    item = f"/api/v1/admin/projects/{created['id']}"
    changed = {**PROJECT, "fields": {**PROJECT["fields"], "name": "Olla"}}  # type: ignore[dict-item]

    assert client.put(item, json=changed, headers=csrf).json()["fields"]["name"] == "Olla"
    assert client.get(item).json()["fields"]["name"] == "Olla"
    assert len(client.get("/api/v1/admin/projects").json()) == 1
    assert client.delete(item, headers=csrf).status_code == 204
    assert client.get(item).json()["error"]["code"] == "content_not_found"


def test_review_translation(client: TestClient, backend: Backend, csrf: dict[str, str]) -> None:
    client.post("/api/v1/admin/projects", json=PROJECT, headers=csrf)

    response = client.post("/api/v1/admin/translations/1/review", headers=csrf)

    assert response.status_code == 200
    assert response.json()["reviewed"] is True
    assert client.post("/api/v1/admin/translations/99/review", headers=csrf).status_code == 404


KNOWLEDGE = {
    "fields": {
        "slug": "graceful-deploys",
        "kind": "problem_solved",
        "start_date": "2026-04-01",
        "technologies": ["Kubernetes"],
        "techniques": ["graceful-shutdown"],
    },
    "locale": "pt",
    "texts": {"title": "Como fazer deploy sem derrubar requisições?", "problem": "Pods paravam."},
}


def test_create_knowledge_entry_without_a_status(
    client: TestClient, backend: Backend, csrf: dict[str, str]
) -> None:
    response = client.post("/api/v1/admin/knowledge", json=KNOWLEDGE, headers=csrf)

    assert response.status_code == 201
    assert response.json()["fields"]["techniques"] == ["graceful-shutdown"]
    assert "status" not in response.json()["fields"]
    assert {t["field"] for t in response.json()["translations"]} == {"title", "problem"}


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "published"},
        {"techniques": ["Graceful Shutdown"]},
        {"kind": "rumour"},
        {"experience_id": 0},
    ],
)
def test_knowledge_fields_are_validated(
    client: TestClient, backend: Backend, csrf: dict[str, str], fields: dict[str, object]
) -> None:
    body = {**KNOWLEDGE, "fields": {**KNOWLEDGE["fields"], **fields}}  # type: ignore[dict-item]

    response = client.post("/api/v1/admin/knowledge", json=body, headers=csrf)

    assert response.status_code == 422
