import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_public_content_service
from app.api.v1.public import PUBLIC_CACHE_CONTROL
from app.domain.content import EntityType
from app.domain.locale import Locale
from app.services.localization import ContentLocalizer
from app.services.public_content import ContentReaders, PublicContentService
from tests.fakes import factories
from tests.fakes.content import FakeContentReader, FakeProjectReader, FakeTranslationReader

INTERNAL_FIELDS = {"id", "sort_order", "created_at", "updated_at", "entity_id", "source"}


@pytest.fixture
def translations() -> FakeTranslationReader:
    reader = FakeTranslationReader()
    reader.add(EntityType.PROJECT, 1, Locale.PT, description="Plataforma de chat")
    reader.add(EntityType.PROJECT, 1, Locale.EN, description="Chat platform")
    return reader


@pytest.fixture(autouse=True)
def public_service(app: FastAPI, translations: FakeTranslationReader) -> None:
    readers = ContentReaders(
        profiles=FakeContentReader([factories.profile()]),
        experiences=FakeContentReader([factories.experience()]),
        projects=FakeProjectReader([factories.project()]),
        education=FakeContentReader([factories.education()]),
        certifications=FakeContentReader([factories.certification()]),
        skills=FakeContentReader([factories.skill()]),
    )
    service = PublicContentService(readers, ContentLocalizer(translations))
    app.dependency_overrides[get_public_content_service] = lambda: service


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/profile",
        "/api/v1/experiences",
        "/api/v1/projects",
        "/api/v1/projects/olla-chat",
        "/api/v1/education",
        "/api/v1/certifications",
        "/api/v1/skills",
        "/api/v1/resume",
    ],
)
def test_public_endpoints_are_cacheable(client: TestClient, path: str) -> None:
    response = client.get(path, params={"lang": "en"})

    assert response.status_code == 200
    assert response.headers["cache-control"] == PUBLIC_CACHE_CONTROL


def test_lang_selects_translation(client: TestClient) -> None:
    en = client.get("/api/v1/projects/olla-chat", params={"lang": "en"}).json()
    pt = client.get("/api/v1/projects/olla-chat").json()

    assert en["description"] == "Chat platform"
    assert pt["description"] == "Plataforma de chat"


def test_unsupported_lang_is_a_validation_error(client: TestClient) -> None:
    response = client.get("/api/v1/projects", params={"lang": "fr"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_unknown_project_returns_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/projects/nope")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "project_not_found"


def _keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys(v)}
    if isinstance(value, list):
        return {k for item in value for k in _keys(item)}
    return set()


def test_resume_exposes_no_internal_fields(client: TestClient) -> None:
    body = client.get("/api/v1/resume", params={"lang": "en"}).json()

    assert _keys(body) & INTERNAL_FIELDS == set()
