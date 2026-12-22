"""Integration tests against a real PostgreSQL (RUN_DB_TESTS=1, DATABASE_URL pointing to a
disposable database). The schema is built with the real migrations; each test runs inside a
transaction that is rolled back, so tests never see each other's data."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Connection, make_url
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.core.database import get_engine

BACKEND_DIR = Path(__file__).resolve().parents[2]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    skip = pytest.mark.skip(reason="set RUN_DB_TESTS=1 with a running PostgreSQL")
    if os.getenv("RUN_DB_TESTS") != "1":
        for item in items:
            if "integration" in item.nodeid:
                item.add_marker(skip)


@pytest.fixture(scope="session")
def migrated() -> None:
    database = make_url(get_settings().database_url).database or ""
    if not database.endswith("_test"):
        pytest.exit(f"Refusing to reset '{database}': integration tests need a *_test database.")
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")


@pytest.fixture
def connection(migrated: None) -> Iterator[Connection]:
    with get_engine().connect() as conn:
        outer = conn.begin()
        yield conn
        outer.rollback()


@pytest.fixture
def db(connection: Connection) -> Iterator[Session]:
    with Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    ) as session:
        yield session
