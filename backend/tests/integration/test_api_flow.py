"""End to end against PostgreSQL: seed the real legacy content, then read it through the API."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, get_translation_runner
from app.api.v1.admin.content import RESOURCES
from app.cli import DEFAULT_LEGACY_DIR, load_legacy_items
from app.domain.content import EntityType, TranslationSource
from app.domain.locale import Locale
from app.repositories.content import SqlAlchemyContentRepository
from app.repositories.translations import SqlAlchemyTranslationStore
from app.services.legacy_import import ProfileSeed
from app.services.seed import SeedService, SeedTarget
from app.services.translation_jobs import TranslationJob


@pytest.fixture
def seeded(db: Session) -> Session:
    targets = {
        r.entity_type: SeedTarget(
            SqlAlchemyContentRepository(db, r.model, *r.order_by()), r.model, r.fields.validated
        )
        for r in RESOURCES
    }
    store = SqlAlchemyTranslationStore(db)
    items = load_legacy_items(
        Path(DEFAULT_LEGACY_DIR), ProfileSeed("Caio Dias", "contact@example.com", "Engenheiro")
    )
    SeedService(targets, store, db).seed(items)
    project = targets[EntityType.PROJECT].store.list_all()[0]
    store.upsert(
        EntityType.PROJECT,
        project.id,
        Locale.EN,
        {"description": "EN text"},
        TranslationSource.MACHINE,
    )
    return db


@pytest.fixture
def db_client(app: FastAPI, seeded: Session) -> Iterator[TestClient]:
    jobs: list[TranslationJob] = []
    app.dependency_overrides[get_db_session] = lambda: seeded
    app.dependency_overrides[get_translation_runner] = lambda: jobs.append
    with TestClient(app, base_url="https://testserver") as client:
        yield client


def test_resume_is_served_in_both_languages_with_fallback(db_client: TestClient) -> None:
    pt = db_client.get("/api/v1/resume", params={"lang": "pt"}).json()
    en = db_client.get("/api/v1/resume", params={"lang": "en"}).json()

    assert pt["profile"]["full_name"] == "Caio Dias"
    assert len(pt["experiences"]) == 6 and len(pt["projects"]) == 10
    assert pt["experiences"][0]["current"] is True
    assert en["projects"][0]["description"] == "EN text"
    assert en["projects"][0]["details"] == pt["projects"][0]["details"]  # falls back to pt


def test_project_by_slug(db_client: TestClient) -> None:
    response = db_client.get("/api/v1/projects/olla-chat")

    assert response.status_code == 200
    assert response.json()["name"] == "Olla Chat"
