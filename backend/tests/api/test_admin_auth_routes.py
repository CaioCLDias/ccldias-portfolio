import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.admin_auth import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE
from app.api.deps import get_auth_service
from tests.fakes.auth import EMAIL, PASSWORD, Harness


@pytest.fixture
def h(app: FastAPI) -> Harness:
    harness = Harness()
    app.dependency_overrides[get_auth_service] = lambda: harness.service
    return harness


def credentials(h: Harness, password: str = PASSWORD) -> dict[str, str]:
    return {"email": EMAIL, "password": password, "totp_code": h.totp.code_for("SECRET")}


def login(client: TestClient, h: Harness) -> dict[str, str]:
    response = client.post("/api/v1/admin/auth/login", json=credentials(h))
    assert response.status_code == 200
    body: dict[str, str] = response.json()
    return body


def test_login_sets_hardened_cookies(client: TestClient, h: Harness) -> None:
    response = client.post(
        "/api/v1/admin/auth/login",
        json=credentials(h),
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    cookies = response.headers.get_list("set-cookie")
    session = next(c for c in cookies if c.startswith(SESSION_COOKIE))
    csrf = next(c for c in cookies if c.startswith(CSRF_COOKIE))
    for cookie in (session, csrf):
        lowered = cookie.lower()
        assert "secure" in lowered and "samesite=strict" in lowered and "path=/" in lowered
    assert "httponly" in session.lower()
    assert "httponly" not in csrf.lower()
    assert response.json()["csrf_token"] == client.cookies[CSRF_COOKIE]


def test_wrong_password_is_401_without_cookies(client: TestClient, h: Harness) -> None:
    response = client.post(
        "/api/v1/admin/auth/login",
        json=credentials(h, password="nope"),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert "set-cookie" not in response.headers


def test_malformed_totp_code_is_rejected_by_validation(client: TestClient, h: Harness) -> None:
    response = client.post(
        "/api/v1/admin/auth/login",
        json={"email": EMAIL, "password": PASSWORD, "totp_code": "abc"},
    )

    assert response.status_code == 422


def test_me_requires_session(client: TestClient, h: Harness) -> None:
    response = client.get("/api/v1/admin/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_me_returns_admin_after_login(client: TestClient, h: Harness) -> None:
    login(client, h)

    assert client.get("/api/v1/admin/auth/me").json() == {"email": EMAIL}


def test_logout_without_csrf_is_403(client: TestClient, h: Harness) -> None:
    login(client, h)

    response = client.post("/api/v1/admin/auth/logout")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"


def test_logout_with_csrf_revokes_session(client: TestClient, h: Harness) -> None:
    body = login(client, h)

    response = client.post("/api/v1/admin/auth/logout", headers={CSRF_HEADER: body["csrf_token"]})

    assert response.status_code == 204
    assert client.get("/api/v1/admin/auth/me").status_code == 401


def test_login_is_rate_limited(client: TestClient, h: Harness) -> None:
    attempt = {"email": EMAIL, "password": "wrong", "totp_code": "000000"}
    statuses = [client.post("/api/v1/admin/auth/login", json=attempt).status_code for _ in range(6)]

    assert statuses[:5] == [401] * 5
    assert statuses[5] == 429
    last = client.post("/api/v1/admin/auth/login", json=attempt)
    assert last.json()["error"]["code"] == "rate_limited"
