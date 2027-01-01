from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_auth_service, get_chat_questions_service
from app.domain.chat import ChatMode, Rating
from app.domain.locale import Locale
from app.services.chat_questions import AskedQuestion, ChatQuestionsService
from tests.fakes.auth import EMAIL, PASSWORD, Harness
from tests.fakes.chat import RecordingHistory

URL = "/api/v1/admin/chat-questions"

ASKED = AskedQuestion(
    id=7,
    created_at=datetime(2026, 12, 23, 12, 0, tzinfo=UTC),
    locale=Locale.PT,
    mode=ChatMode.INTERVIEW,
    question="Ele conhece Go?",
    answer="Sim [Projeto: D11].",
    outcome="answered",
    decline_reason=None,
    tools=["get_project"],
    latency_ms=1200,
    rating=Rating.DOWN,
    flagged=True,
)


@pytest.fixture
def auth(app: FastAPI) -> Harness:
    harness = Harness()
    app.dependency_overrides[get_auth_service] = lambda: harness.service
    return harness


@pytest.fixture
def history(app: FastAPI) -> RecordingHistory:
    history = RecordingHistory([ASKED])
    app.dependency_overrides[get_chat_questions_service] = lambda: ChatQuestionsService(history)
    return history


def login(client: TestClient, auth: Harness) -> None:
    response = client.post(
        "/api/v1/admin/auth/login",
        json={"email": EMAIL, "password": PASSWORD, "totp_code": auth.totp.code_for("SECRET")},
    )
    assert response.status_code == 200


def test_requires_a_session(client: TestClient, auth: Harness, history: RecordingHistory) -> None:
    assert client.get(URL).status_code == 401
    assert history.calls == []


def test_lists_the_questions_with_filters(
    client: TestClient, auth: Harness, history: RecordingHistory
) -> None:
    login(client, auth)

    response = client.get(
        URL,
        params={
            "outcome": "answered",
            "mode": "interview",
            "rating": "down",
            "flagged": "true",
            "limit": 10,
        },
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0] == {
        "id": 7,
        "created_at": "2026-12-23T12:00:00Z",
        "locale": "pt",
        "mode": "interview",
        "question": "Ele conhece Go?",
        "answer": "Sim [Projeto: D11].",
        "outcome": "answered",
        "decline_reason": None,
        "tools": ["get_project"],
        "latency_ms": 1200,
        "rating": "down",
        "flagged": True,
    }
    (filters, limit, offset) = history.calls[0]
    assert (filters.outcome, filters.mode, filters.rating, filters.flagged, limit, offset) == (
        "answered",
        ChatMode.INTERVIEW,
        Rating.DOWN,
        True,
        10,
        0,
    )


def test_rejects_unknown_filters(
    client: TestClient, auth: Harness, history: RecordingHistory
) -> None:
    login(client, auth)

    assert client.get(URL, params={"outcome": "nope"}).status_code == 422
    assert client.get(URL, params={"limit": 1000}).status_code == 422
    assert client.get(URL, params={"rating": "meh"}).status_code == 422
    assert client.get(URL, params={"flagged": "maybe"}).status_code == 422
