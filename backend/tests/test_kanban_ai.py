import json

import pytest
from fastapi.testclient import TestClient

from app.ai import OpenRouterRequestError
from app.kanban_ai import (
    AiChatRequest,
    AiStructuredResponse,
    apply_la_carta_container_shortcuts,
    apply_move_by_title_instruction,
    apply_only_card_column_move,
    board_integrity_errors,
    build_kanban_ai_messages,
    extract_board_json_from_text,
    move_card_by_title_to_column_hint,
    normalize_ai_parsed_response,
    run_kanban_ai_turn,
    structured_output_schema,
    user_message_looks_spanish,
)
from app.kanban_seed import INITIAL_BOARD
from app.main import app
from app.schemas import Board


@pytest.fixture()
def client(tmp_path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("PM_DATABASE_PATH", str(tmp_path / "pm.sqlite3"))
    with TestClient(app) as test_client:
        yield test_client


def test_prompt_includes_board_json_and_history() -> None:
    from app.kanban_ai import ChatMessage

    history_user_content = "Earlier question about backlog."
    messages = build_kanban_ai_messages(
        board=INITIAL_BOARD,
        user_message="What is in Discovery?",
        history=[
            ChatMessage(role="user", content=history_user_content),
            ChatMessage(role="assistant", content="I'll check the board JSON."),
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


def test_apply_only_card_moves_from_discovery_to_backlog() -> None:
    board = INITIAL_BOARD.model_copy(deep=True)
    prompt = "mueve la unica carta que esta en discovery al container de backlog"

    updated = apply_only_card_column_move(board, prompt)

    assert updated is not None
    discovery_ids = next(column.cardIds for column in updated.columns if column.id == "col-discovery")
    backlog_ids = next(column.cardIds for column in updated.columns if column.id == "col-backlog")
    assert "card-3" not in discovery_ids
    assert "card-3" in backlog_ids


def test_apply_only_card_accepts_carte_typo_and_que_existe() -> None:
    board = INITIAL_BOARD.model_copy(deep=True)
    prompt = "mueve la unica carte que existe en discovery al container de backlog"

    updated = apply_only_card_column_move(board, prompt)

    assert updated is not None
    backlog_ids = next(column.cardIds for column in updated.columns if column.id == "col-backlog")
    assert "card-3" in backlog_ids


def test_user_message_looks_spanish_heuristic() -> None:
    assert user_message_looks_spanish("mueve la carta X") is True
    assert user_message_looks_spanish("Move card X to Done") is False


def test_la_carta_del_container_al_container() -> None:
    board = INITIAL_BOARD.model_copy(deep=True)
    updated = apply_la_carta_container_shortcuts(
        board,
        "mueve la carta del container de Discovery al container de Backlog",
    )
    assert updated is not None
    assert "card-3" in next(c.cardIds for c in updated.columns if c.id == "col-backlog")


def test_la_carta_al_container_solo_con_una_carta_en_tablero() -> None:
    dump = INITIAL_BOARD.model_dump()
    only_id = dump["columns"][0]["cardIds"][0]
    board = Board.model_validate(
        {
            "columns": [
                {"id": "col-a", "title": "Origen", "cardIds": [only_id]},
                {"id": "col-b", "title": "Destino", "cardIds": []},
            ],
            "cards": {only_id: dump["cards"][only_id]},
        }
    )

    updated = apply_la_carta_container_shortcuts(
        board,
        "mueve la carta al container de Destino",
    )
    assert updated is not None
    assert only_id in next(c.cardIds for c in updated.columns if c.id == "col-b")


def test_move_card_title_to_column_without_desde_hasta() -> None:
    board = INITIAL_BOARD.model_copy(deep=True)
    updated = apply_move_by_title_instruction(
        board,
        "mueve Prototype analytics view al container de Backlog",
    )
    assert updated is not None
    backlog = next(column for column in updated.columns if column.id == "col-backlog")
    assert "card-3" in backlog.cardIds
    assert "card-3" not in next(
        column.cardIds for column in updated.columns if column.id == "col-discovery"
    )


def test_move_card_by_title_to_column_hint() -> None:
    board = INITIAL_BOARD.model_copy(deep=True)
    out = move_card_by_title_to_column_hint(board, "Prototype analytics view", "Backlog")
    assert "card-3" in next(c.cardIds for c in out.columns if c.id == "col-backlog")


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


def test_deterministic_move_does_not_call_openrouter(monkeypatch: pytest.MonkeyPatch) -> None:
    called: dict[str, int] = {"n": 0}

    def boom(*_args, **_kwargs) -> str:  # noqa: ANN001
        called["n"] += 1
        raise AssertionError("OpenRouter should not be called for a deterministic move")

    monkeypatch.setattr("app.kanban_ai.complete_openrouter_json_schema", boom)
    monkeypatch.setattr("app.kanban_ai.complete_openrouter_plain_json", boom)
    monkeypatch.setattr("app.kanban_ai.complete_openrouter_plain_text_json", boom)

    result = run_kanban_ai_turn(
        board=INITIAL_BOARD,
        user_message="mueve la unica carta que esta en discovery al container de backlog",
        history=[],
    )

    assert called["n"] == 0
    assert "card-3" in next(
        column.cardIds
        for column in result.board_update.columns
        if column.id == "col-backlog"
    )


def test_run_kanban_non_json_model_output_still_applies_deterministic_move(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When the API returns plain text instead of JSON, parse fails but moves can still apply."""

    def fake_schema(*args, **kwargs):  # noqa: ANN001
        return "La tarjeta se ha movido al Backlog."

    monkeypatch.setattr("app.kanban_ai.complete_openrouter_json_schema", fake_schema)

    result = run_kanban_ai_turn(
        board=INITIAL_BOARD,
        user_message="mueve la unica carta que esta en discovery al container de backlog",
        history=[],
    )

    assert result.reply == "Listo: actualicé el tablero."
    backlog_ids = next(column.cardIds for column in result.board_update.columns if column.id == "col-backlog")
    assert "card-3" in backlog_ids


def test_run_kanban_only_card_move_localized_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = json.dumps({"reply": "Card moved to Backlog", "board_update": None})

    def fake_schema(*args, **kwargs):  # noqa: ANN001
        return payload

    monkeypatch.setattr("app.kanban_ai.complete_openrouter_json_schema", fake_schema)

    result = run_kanban_ai_turn(
        board=INITIAL_BOARD,
        user_message="mueve la unica carta que esta en discovery al container de backlog",
        history=[],
    )

    assert result.reply == "Listo: actualicé el tablero."
    backlog_ids = next(column.cardIds for column in result.board_update.columns if column.id == "col-backlog")
    assert "card-3" in backlog_ids


def test_invalid_ai_json_falls_back_to_text_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_schema(*args, **kwargs):  # noqa: ANN001
        return "{not-json"

    monkeypatch.setattr("app.kanban_ai.complete_openrouter_json_schema", fake_schema)
    monkeypatch.setattr("app.kanban_ai.complete_openrouter_plain_json", fake_schema)
    monkeypatch.setattr("app.kanban_ai.complete_openrouter_plain_text_json", fake_schema)

    result = run_kanban_ai_turn(
        board=INITIAL_BOARD,
        user_message="Hello",
        history=[],
    )
    assert result.board_update is None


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
