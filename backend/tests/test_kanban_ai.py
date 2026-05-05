import json

import pytest
from fastapi.testclient import TestClient

from app.ai import OpenRouterRequestError
from app.kanban_ai import (
    AiChatRequest,
    AiStructuredResponse,
    apply_move_by_title_instruction,
    board_integrity_errors,
    build_kanban_ai_messages,
    extract_board_json_from_text,
    normalize_ai_parsed_response,
    run_kanban_ai_turn,
    structured_output_schema,
)
from app.kanban_seed import INITIAL_BOARD
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("PM_DATABASE_PATH", str(tmp_path / "pm.sqlite3"))
    with TestClient(app) as test_client:
        yield test_client


def test_prompt_includes_board_json_and_history() -> None:
    history_user_content = "Earlier question about backlog."
    messages = build_kanban_ai_messages(
        board=INITIAL_BOARD,
        user_message="What is in Discovery?",
        history=[
            {"role": "user", "content": history_user_content},
            {"role": "assistant", "content": "I'll check the board JSON."},
        ],
    )

    system = messages[0]["content"]
    assert "CURRENT_BOARD_JSON" in system
    assert '"columns"' in system
    assert history_user_content in "".join(message["content"] for message in messages)


def test_structured_schema_includes_board_definition() -> None:
    schema = structured_output_schema()
    defs = schema.get("$defs")

    assert isinstance(defs, dict)
    assert "Board" in defs


def test_board_integrity_detects_duplicates() -> None:
    broken = INITIAL_BOARD.model_copy(deep=True)
    broken.columns[0].cardIds.append(broken.columns[1].cardIds[0])

    errors = board_integrity_errors(broken)

    assert any("Duplicate card id" in error for error in errors)


def test_normalize_fills_reply_when_only_board_payload() -> None:
    board_payload = INITIAL_BOARD.model_dump()
    normalized = normalize_ai_parsed_response(board_payload)

    assert normalized["reply"]
    assert normalized["board_update"] == board_payload


def test_extract_board_json_from_embedded_reply() -> None:
    board_payload = INITIAL_BOARD.model_dump_json()
    text = f"Moved.\n\nBoard JSON:\n```json\n{board_payload}\n```"

    extracted = extract_board_json_from_text(text)

    assert extracted is not None
    assert extracted["columns"]


def test_apply_move_by_title_moves_card() -> None:
    board = INITIAL_BOARD.model_copy(deep=True)
    review = next(column for column in board.columns if column.id == "col-review")
    done = next(column for column in board.columns if column.id == "col-done")
    review.cardIds.append("card-7")

    updated = apply_move_by_title_instruction(
        board,
        'mueve la carta "Ship marketing page" desde el container Review al container Done',
    )

    assert updated is not None
    done_ids = next(column.cardIds for column in updated.columns if column.id == "col-done")
    review_ids = next(column.cardIds for column in updated.columns if column.id == "col-review")
    assert "card-7" in done_ids
    assert "card-7" not in review_ids


def test_invalid_ai_json_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_schema(*args, **kwargs):  # noqa: ANN001
        return "{not-json"

    monkeypatch.setattr("app.kanban_ai.complete_openrouter_json_schema", fake_schema)
    monkeypatch.setattr("app.kanban_ai.complete_openrouter_plain_json", fake_schema)
    monkeypatch.setattr("app.kanban_ai.complete_openrouter_plain_text_json", fake_schema)

    with pytest.raises(OpenRouterRequestError):
        run_kanban_ai_turn(
            board=INITIAL_BOARD,
            user_message="Hello",
            history=[],
        )


def test_invalid_board_payload_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    invalid_payload = json.dumps(
        {
            "reply": "Broken board.",
            "board_update": {
                "columns": [{"id": "col-backlog", "title": "Backlog", "cardIds": ["missing"]}],
                "cards": {},
            },
        }
    )

    def fake_schema(*args, **kwargs):  # noqa: ANN001
        return invalid_payload

    monkeypatch.setattr("app.kanban_ai.complete_openrouter_json_schema", fake_schema)

    with pytest.raises(OpenRouterRequestError):
        run_kanban_ai_turn(
            board=INITIAL_BOARD,
            user_message="Break it",
            history=[],
        )


def test_ai_chat_persists_board_update(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    updated = INITIAL_BOARD.model_copy(deep=True)
    updated.columns[0].title = "AI Renamed"

    def fake_turn(*args, **kwargs):  # noqa: ANN001
        return AiStructuredResponse(reply="Renamed.", board_update=updated)

    monkeypatch.setattr("app.main.run_kanban_ai_turn", fake_turn)

    response = client.post(
        "/api/users/user/ai/chat",
        json=AiChatRequest(message="Rename first column", history=[]).model_dump(),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["board_changed"] is True
    assert payload["reply"] == "Renamed."

    board_response = client.get("/api/users/user/board")
    assert board_response.status_code == 200
    assert board_response.json()["columns"][0]["title"] == "AI Renamed"


def test_ai_chat_skips_persist_when_no_board_update(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    before = client.get("/api/users/user/board").json()

    def fake_turn(*args, **kwargs):  # noqa: ANN001
        return AiStructuredResponse(reply="Just chatting.", board_update=None)

    monkeypatch.setattr("app.main.run_kanban_ai_turn", fake_turn)

    response = client.post(
        "/api/users/user/ai/chat",
        json=AiChatRequest(message="Hello", history=[]).model_dump(),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["board_changed"] is False

    after = client.get("/api/users/user/board").json()
    assert after == before
