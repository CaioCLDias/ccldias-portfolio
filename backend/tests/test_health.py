from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app
from tests.conftest import FakeDatabaseProbe
from tests.test_config import PROD_KEY


def test_liveness_returns_ok_and_version(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "1.2.3"}


def test_readiness_ok_when_database_reachable(client: TestClient) -> None:
    response = client.get("/api/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "version": "1.2.3", "database": "ok"}


def test_readiness_503_when_database_unreachable(
    client: TestClient, database_probe: FakeDatabaseProbe
) -> None:
    database_probe.reachable = False

    response = client.get("/api/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "version": "1.2.3",
        "database": "unreachable",
    }


def test_docs_enabled_outside_production(client: TestClient) -> None:
    assert client.get("/api/docs").status_code == 200
    assert client.get("/api/openapi.json").status_code == 200


def test_docs_disabled_in_production() -> None:
    prod = Settings(
        env="prod",
        data_encryption_key=SecretStr(PROD_KEY),
        cors_origins=["https://ccldias.com"],
        site_url="https://ccldias.com",
    )

    with TestClient(create_app(prod)) as prod_client:
        assert prod_client.get("/api/docs").status_code == 404
        assert prod_client.get("/api/openapi.json").status_code == 404


def test_cors_allows_only_configured_origin(client: TestClient) -> None:
    preflight = {"Access-Control-Request-Method": "GET"}
    allowed = client.options(
        "/api/health", headers={"Origin": "http://localhost:5173", **preflight}
    )
    blocked = client.options("/api/health", headers={"Origin": "https://evil.example", **preflight})

    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in blocked.headers
