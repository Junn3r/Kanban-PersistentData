from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.kanban_ai import AiStructuredResponse
from app.kanban_seed import INITIAL_BOARD
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("PM_DATABASE_PATH", str(tmp_path / "pm.sqlite3"))
    monkeypatch.setenv("PM_SECRET_KEY", "boards-test-secret")
    with TestClient(app) as test_client:
        yield test_client


def _register(client: TestClient, username: str = "alice", password: str = "supersecret") -> dict:
    response = client.post(
        "/api/auth/register",
        json={"username": username, "password": password},
    )
    assert response.status_code == 201
    return response.json()


def _logout(client: TestClient) -> None:
    client.post("/api/auth/logout")
    client.cookies.clear()


def test_register_seeds_one_board(client: TestClient) -> None:
    _register(client)
    response = client.get("/api/boards")
    assert response.status_code == 200
    summaries = response.json()
    assert len(summaries) == 1
    assert summaries[0]["title"] == "My Board"
    assert summaries[0]["column_count"] == len(INITIAL_BOARD.columns)
    assert summaries[0]["card_count"] == len(INITIAL_BOARD.cards)


def test_list_boards_requires_auth(client: TestClient) -> None:
    response = client.get("/api/boards")
    assert response.status_code == 401


def test_create_board_with_default_layout(client: TestClient) -> None:
    _register(client)
    response = client.post("/api/boards", json={"title": "Roadmap"})
    assert response.status_code == 201
    payload = response.json()
    assert payload["title"] == "Roadmap"
    assert payload["board"]["columns"]
    assert payload["board"]["cards"]


def test_create_board_with_custom_layout(client: TestClient) -> None:
    _register(client)
    custom = {
        "columns": [
            {"id": "col-todo", "title": "Todo", "cardIds": ["c1"]},
            {"id": "col-done", "title": "Done", "cardIds": []},
        ],
        "cards": {
            "c1": {
                "id": "c1",
                "title": "First",
                "details": "Bootstrap project",
                "labels": ["urgent", "backend"],
                "priority": "high",
                "due_date": "2026-12-31",
                "assignee": "alice",
            }
        },
    }
    response = client.post(
        "/api/boards",
        json={"title": "Custom", "board": custom},
    )
    assert response.status_code == 201
    body = response.json()
    card = body["board"]["cards"]["c1"]
    assert card["labels"] == ["urgent", "backend"]
    assert card["priority"] == "high"
    assert card["due_date"] == "2026-12-31"
    assert card["assignee"] == "alice"


def test_create_board_rejects_invalid_priority(client: TestClient) -> None:
    _register(client)
    custom = {
        "columns": [{"id": "c", "title": "T", "cardIds": ["card-x"]}],
        "cards": {
            "card-x": {
                "id": "card-x",
                "title": "T",
                "details": "x",
                "priority": "EXTREME",
            }
        },
    }
    response = client.post("/api/boards", json={"title": "Bad", "board": custom})
    assert response.status_code == 422


def test_create_board_rejects_bad_due_date(client: TestClient) -> None:
    _register(client)
    custom = {
        "columns": [{"id": "c", "title": "T", "cardIds": ["card-x"]}],
        "cards": {
            "card-x": {
                "id": "card-x",
                "title": "T",
                "details": "x",
                "due_date": "31-12-2026",
            }
        },
    }
    response = client.post("/api/boards", json={"title": "Bad", "board": custom})
    assert response.status_code == 422


def test_get_update_delete_board(client: TestClient) -> None:
    _register(client)
    create_response = client.post("/api/boards", json={"title": "Roadmap"})
    board_id = create_response.json()["id"]

    fetched = client.get(f"/api/boards/{board_id}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Roadmap"

    renamed = client.put(f"/api/boards/{board_id}", json={"title": "2026 Plan"})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "2026 Plan"

    deleted = client.delete(f"/api/boards/{board_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/boards/{board_id}").status_code == 404


def test_update_board_full_payload(client: TestClient) -> None:
    _register(client)
    summary = client.get("/api/boards").json()[0]
    board_id = summary["id"]

    new_board = INITIAL_BOARD.model_dump()
    new_board["columns"][0]["title"] = "Renamed Backlog"
    response = client.put(
        f"/api/boards/{board_id}",
        json={"title": "New Title", "board": new_board},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["title"] == "New Title"
    assert payload["board"]["columns"][0]["title"] == "Renamed Backlog"


def test_update_board_rejects_empty_body(client: TestClient) -> None:
    _register(client)
    summary = client.get("/api/boards").json()[0]
    response = client.put(f"/api/boards/{summary['id']}", json={})
    assert response.status_code == 422


def test_user_cannot_see_other_users_board(client: TestClient) -> None:
    _register(client, "alice")
    alice_board = client.get("/api/boards").json()[0]
    _logout(client)

    _register(client, "bob")
    # Bob sees only his own board, not Alice's.
    bob_boards = client.get("/api/boards").json()
    assert all(board["id"] != alice_board["id"] for board in bob_boards)

    # Bob cannot read Alice's board directly.
    response = client.get(f"/api/boards/{alice_board['id']}")
    assert response.status_code == 403

    # Bob cannot edit it either.
    response = client.put(
        f"/api/boards/{alice_board['id']}", json={"title": "Hijack"}
    )
    assert response.status_code == 403

    response = client.delete(f"/api/boards/{alice_board['id']}")
    assert response.status_code == 403


def test_ai_chat_on_board_requires_ownership(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client, "alice")
    alice_board_id = client.get("/api/boards").json()[0]["id"]
    _logout(client)

    _register(client, "bob")
    response = client.post(
        f"/api/boards/{alice_board_id}/ai/chat",
        json={"message": "hello", "history": []},
    )
    assert response.status_code == 403


def test_ai_chat_on_board_persists_updates(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client, "alice")
    board_id = client.get("/api/boards").json()[0]["id"]

    renamed = INITIAL_BOARD.model_copy(deep=True)
    renamed.columns[0].title = "AI Renamed"

    def fake_turn(*_args, **_kwargs):  # noqa: ANN001
        return AiStructuredResponse(reply="Done.", board_update=renamed)

    monkeypatch.setattr("app.main.run_kanban_ai_turn", fake_turn)

    response = client.post(
        f"/api/boards/{board_id}/ai/chat",
        json={"message": "Rename first column", "history": []},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["board_changed"] is True
    assert body["board"]["columns"][0]["title"] == "AI Renamed"

    refreshed = client.get(f"/api/boards/{board_id}").json()
    assert refreshed["board"]["columns"][0]["title"] == "AI Renamed"


def test_ai_chat_on_board_no_change_does_not_persist(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client, "alice")
    board_id = client.get("/api/boards").json()[0]["id"]

    def fake_turn(*_args, **_kwargs):  # noqa: ANN001
        return AiStructuredResponse(reply="No change.", board_update=None)

    monkeypatch.setattr("app.main.run_kanban_ai_turn", fake_turn)

    before = client.get(f"/api/boards/{board_id}").json()
    response = client.post(
        f"/api/boards/{board_id}/ai/chat",
        json={"message": "hello", "history": []},
    )
    assert response.status_code == 200
    assert response.json()["board_changed"] is False
    assert client.get(f"/api/boards/{board_id}").json() == before
