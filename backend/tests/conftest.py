from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_database_probe
from app.api.rate_limit import limiter
from app.core.config import Settings, get_settings
from app.main import create_app


@dataclass
class FakeDatabaseProbe:
    reachable: bool = True

    def is_reachable(self) -> bool:
        return self.reachable


@pytest.fixture
def settings() -> Settings:
    return Settings(env="test", app_version="1.2.3")


@pytest.fixture
def database_probe() -> FakeDatabaseProbe:
    return FakeDatabaseProbe()


@pytest.fixture
def app(settings: Settings, database_probe: FakeDatabaseProbe) -> FastAPI:
    limiter.reset()
    application = create_app(settings)
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_database_probe] = lambda: database_probe
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    # https so that Secure (and __Host-) cookies round-trip like in a browser.
    with TestClient(app, base_url="https://testserver", raise_server_exceptions=False) as c:
        yield c
