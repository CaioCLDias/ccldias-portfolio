import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.admin_auth import CSRF_HEADER
from app.api.deps import get_auth_service, get_media_service
from app.services.media import MAX_UPLOAD_BYTES, MediaService
from tests.fakes.auth import EMAIL, PASSWORD, Harness
from tests.fakes.media import MediaWorld

URL = "/api/v1/admin/media"


@pytest.fixture
def auth(app: FastAPI) -> Harness:
    harness = Harness()
    app.dependency_overrides[get_auth_service] = lambda: harness.service
    return harness


@pytest.fixture
def world(app: FastAPI, auth: Harness) -> MediaWorld:
    world = MediaWorld()
    app.dependency_overrides[get_media_service] = lambda: MediaService(world.deps())
    return world


@pytest.fixture
def csrf(client: TestClient, auth: Harness, world: MediaWorld) -> dict[str, str]:
    response = client.post(
        "/api/v1/admin/auth/login",
        json={"email": EMAIL, "password": PASSWORD, "totp_code": auth.totp.code_for("SECRET")},
    )
    assert response.status_code == 200
    return {CSRF_HEADER: response.json()["csrf_token"]}


def _file(data: bytes) -> dict[str, tuple[str, bytes, str]]:
    return {"file": ("photo.jpg", data, "image/jpeg")}


def test_media_routes_require_a_session(client: TestClient, world: MediaWorld) -> None:
    assert client.get(URL).status_code == 401
    assert client.post(URL, files=_file(b"img")).status_code == 401
    assert client.delete(f"{URL}/1").status_code == 401


def test_upload_without_csrf_is_403(
    client: TestClient, world: MediaWorld, csrf: dict[str, str]
) -> None:
    assert client.post(URL, files=_file(b"img-photo")).status_code == 403
    assert not world.storage.objects


def test_upload_returns_the_public_url(
    client: TestClient, world: MediaWorld, csrf: dict[str, str]
) -> None:
    response = client.post(URL, files=_file(b"img-photo"), headers=csrf)

    assert response.status_code == 201
    body = response.json()
    assert body["url"].startswith("https://cdn.example.test/images/")
    assert set(body) == {"id", "url", "width", "height", "size_bytes", "created_at"}
    assert client.get(URL).json()[0]["id"] == body["id"]


def test_a_non_image_is_422_in_the_error_envelope(
    client: TestClient, world: MediaWorld, csrf: dict[str, str]
) -> None:
    response = client.post(URL, files=_file(b"%PDF-1.7"), headers=csrf)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unsupported_image"


def test_an_oversized_upload_is_422(
    client: TestClient, world: MediaWorld, csrf: dict[str, str]
) -> None:
    response = client.post(URL, files=_file(b"img" + b"x" * MAX_UPLOAD_BYTES), headers=csrf)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "media_too_large"


def test_deleting_an_image_in_use_is_409(
    client: TestClient, world: MediaWorld, csrf: dict[str, str]
) -> None:
    created = client.post(URL, files=_file(b"img-photo"), headers=csrf).json()
    world.usage.used_urls.add(created["url"])

    response = client.delete(f"{URL}/{created['id']}", headers=csrf)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "media_in_use"


def test_delete_is_204(client: TestClient, world: MediaWorld, csrf: dict[str, str]) -> None:
    created = client.post(URL, files=_file(b"img-photo"), headers=csrf).json()

    assert client.delete(f"{URL}/{created['id']}", headers=csrf).status_code == 204
    assert client.get(URL).json() == []
