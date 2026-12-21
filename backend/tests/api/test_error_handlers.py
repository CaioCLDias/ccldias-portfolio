import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.api.error_handlers import STATUS_BY_ERROR, status_for
from app.core.errors import (
    AuthenticationError,
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitExceededError,
)


class ProjectNotFoundError(NotFoundError):
    code = "project_not_found"


class Payload(BaseModel):
    name: str
    secret_value: int


@pytest.fixture
def routes(app: FastAPI) -> FastAPI:
    @app.get("/boom/not-found")
    def not_found() -> None:
        raise ProjectNotFoundError("Project 'x' does not exist.", details={"slug": "x"})

    @app.get("/boom/conflict")
    def conflict() -> None:
        raise ConflictError()

    @app.get("/boom/unexpected")
    def unexpected() -> None:
        raise RuntimeError("database password is hunter2")

    @app.post("/boom/validate")
    def validate(payload: Payload) -> Payload:
        return payload

    return app


def test_domain_error_uses_envelope_and_subclass_code(routes: FastAPI, client: TestClient) -> None:
    response = client.get("/boom/not-found")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "project_not_found",
            "message": "Project 'x' does not exist.",
            "details": {"slug": "x"},
        }
    }


def test_domain_error_without_message_uses_default(routes: FastAPI, client: TestClient) -> None:
    response = client.get("/boom/conflict")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"
    assert response.json()["error"]["message"] == ConflictError.default_message


def test_unexpected_error_is_generic_and_does_not_leak(routes: FastAPI, client: TestClient) -> None:
    response = client.get("/boom/unexpected")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "hunter2" not in response.text


def test_validation_error_does_not_echo_input(routes: FastAPI, client: TestClient) -> None:
    response = client.post("/boom/validate", json={"name": "ok", "secret_value": "s3cr3t-token"})

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert body["details"]["fields"][0]["loc"] == ["body", "secret_value"]
    assert "s3cr3t-token" not in response.text


def test_unknown_route_uses_envelope(client: TestClient) -> None:
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (ProjectNotFoundError(), 404),
        (AuthenticationError(), 401),
        (PermissionDeniedError(), 403),
        (RateLimitExceededError(), 429),
        (DomainError(), 400),
    ],
)
def test_status_resolution_follows_class_hierarchy(error: DomainError, expected: int) -> None:
    assert status_for(error) == expected


def test_every_mapped_error_has_a_unique_code() -> None:
    codes = [cls.code for cls in STATUS_BY_ERROR]

    assert len(codes) == len(set(codes))
