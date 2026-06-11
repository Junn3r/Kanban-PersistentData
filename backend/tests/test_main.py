import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import initialize_database
from app.kanban_seed import INITIAL_BOARD
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("PM_DATABASE_PATH", str(tmp_path / "pm.sqlite3"))
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_message_endpoint(client: TestClient) -> None:
    response = client.get("/api/message")

    assert response.status_code == 200
    assert response.json() == {"message": "Hello from FastAPI"}


def test_index_serves_static_html(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert (
        "Project Management MVP" in response.text
        or "Kanban Studio" in response.text
    )


def test_database_creation_seeds_default_user_and_board(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_path = tmp_path / "pm.sqlite3"
    monkeypatch.setenv("PM_DATABASE_PATH", str(database_path))

    initialize_database()

    with sqlite3.connect(database_path) as connection:
        user = connection.execute(
            "SELECT username, password_hash, display_name FROM users WHERE username = 'user'"
        ).fetchone()
        board = connection.execute(
            "SELECT title, board_json FROM boards"
        ).fetchone()

    assert user is not None
    assert user[0] == "user"
    # Default password is now hashed (PBKDF2), not plaintext.
    assert user[1] and user[1].startswith("pbkdf2_")
    assert user[2]
    assert board is not None
    assert board[0]
    assert "col-backlog" in board[1]


def test_read_default_user_board(client: TestClient) -> None:
    response = client.get("/api/users/user/board")

    assert response.status_code == 200
    assert response.json() == INITIAL_BOARD.model_dump()


def test_update_default_user_board(client: TestClient) -> None:
    board = INITIAL_BOARD.model_copy(deep=True)
    board.columns[0].title = "Ideas"

    update_response = client.put("/api/users/user/board", json=board.model_dump())
    read_response = client.get("/api/users/user/board")

    assert update_response.status_code == 200
    assert update_response.json()["columns"][0]["title"] == "Ideas"
    assert read_response.json()["columns"][0]["title"] == "Ideas"


def test_invalid_board_payload_is_rejected(client: TestClient) -> None:
    payload = INITIAL_BOARD.model_dump()
    payload["columns"][0]["cardIds"].append("missing-card")

    response = client.put("/api/users/user/board", json=payload)

    assert response.status_code == 422


def test_unknown_user_board_returns_404(client: TestClient) -> None:
    response = client.get("/api/users/unknown/board")

    assert response.status_code == 404


def test_ai_connectivity_reports_missing_key(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    response = client.get("/api/ai/connectivity")

    assert response.status_code == 503
    assert response.json()["detail"] == "OPENROUTER_API_KEY is not configured."


def test_ai_connectivity_returns_mocked_answer(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.main.run_connectivity_check", lambda: "4")
    monkeypatch.setattr("app.main.OPENROUTER_MODEL", "openai/test-model:free")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    response = client.get("/api/ai/connectivity")

    assert response.status_code == 200
    assert response.json() == {
        "model": "openai/test-model:free",
        "answer": "4",
    }
