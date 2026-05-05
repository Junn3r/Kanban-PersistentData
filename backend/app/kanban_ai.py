import json
import os
import re
import unicodedata
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from app.ai import (
    OpenRouterRequestError,
    complete_openrouter_json_schema,
    complete_openrouter_plain_json,
    complete_openrouter_plain_text_json,
    parse_json_object,
)
from app.schemas import Board


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AiChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = Field(default_factory=list)


class AiStructuredResponse(BaseModel):
    reply: str
    board_update: Board | None = None


def board_integrity_errors(board: Board) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for column in board.columns:
        for card_id in column.cardIds:
            if card_id in seen:
                errors.append(f"Duplicate card id in columns: {card_id}")
            seen.add(card_id)
            if card_id not in board.cards:
                errors.append(f"Column {column.id} references missing card id: {card_id}")
    for card_id in board.cards:
        if card_id not in seen:
            errors.append(f"Card {card_id} is not listed in any column.cardIds")
    return errors


def normalize_ai_parsed_response(parsed: dict[str, Any]) -> dict[str, Any]:
    """
    Models sometimes return slightly invalid shapes, e.g. only board_update fields at the top level,
    or omit reply. Coerce toward AiStructuredResponse before Pydantic validation.
    """

    if "reply" not in parsed and "columns" in parsed and "cards" in parsed:
        return {"reply": "Updated the board.", "board_update": parsed}

    update = parsed.get("board_update")
    if isinstance(update, dict) and "columns" in update and "cards" in update:
        parsed = {**parsed, "board_update": update}

    if isinstance(parsed.get("board_update"), dict):
        inner = parsed["board_update"]
        if "board_update" in inner and isinstance(inner["board_update"], dict):
            parsed["board_update"] = inner["board_update"]

    if "reply" not in parsed:
        if parsed.get("board_update") is None:
            parsed["reply"] = "OK."
        else:
            parsed["reply"] = "Updated the board."

    return parsed


def extract_board_json_from_text(text: str) -> dict[str, Any] | None:
    if '{"columns"' not in text and '"columns"' not in text:
        return None

    fence_match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
    if fence_match:
        try:
            candidate = json.loads(fence_match.group(1))
            if isinstance(candidate, dict) and "columns" in candidate and "cards" in candidate:
                return candidate
        except json.JSONDecodeError:
            pass

    start = text.find('{"columns"')
    if start == -1:
        start = text.find('{\n  "columns"')
    if start == -1:
        return None

    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                snippet = text[start : index + 1]
                try:
                    candidate = json.loads(snippet)
                except json.JSONDecodeError:
                    return None
                if isinstance(candidate, dict) and "columns" in candidate and "cards" in candidate:
                    return candidate
                return None

    return None


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    stripped = "".join(character for character in decomposed if not unicodedata.combining(character))
    return " ".join(stripped.split())


def find_column_by_hint(board: Board, hint: str):
    wanted = normalize_text(hint)
    if not wanted:
        return None

    best = None
    for column in board.columns:
        title = normalize_text(column.title)
        cid = normalize_text(column.id)
        if wanted == title or wanted == cid or wanted in title or title in wanted:
            best = column
            break

    return best


def find_cards_by_title_query(board: Board, query: str) -> list[tuple[str, str]]:
    wanted = normalize_text(query)
    if not wanted:
        return []

    matches: list[tuple[str, str]] = []
    for card_id, card in board.cards.items():
        title = normalize_text(card.title)
        if wanted == title or wanted in title or title in wanted:
            matches.append((card_id, card.title))

    return matches


def locate_card_column(board: Board, card_id: str):
    for column in board.columns:
        if card_id in column.cardIds:
            return column
    return None


def apply_move_by_title_instruction(board: Board, message: str) -> Board | None:
    pattern = re.compile(
        r"mueve\s+(?:la\s+)?(?:carta\s+)?[\"“]?(.+?)[\"”]?\s+"
        r"desde\s+(?:el\s+)?(?:container|contenedor|columna|column)\s+(.+?)\s+"
        r"(?:hasta|al|a)\s+(?:el\s+)?(?:container|contenedor|columna|column)\s+(.+)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(message)
    if not match:
        return None

    card_query = match.group(1).strip()
    from_hint = match.group(2).strip()
    to_hint = match.group(3).strip()

    candidates = find_cards_by_title_query(board, card_query)
    if not candidates:
        raise OpenRouterRequestError(f"No card title matched: {card_query}")
    if len(candidates) > 1:
        raise OpenRouterRequestError(
            "Multiple cards matched the title. Be more specific."
        )

    card_id = candidates[0][0]

    from_column = find_column_by_hint(board, from_hint)
    to_column = find_column_by_hint(board, to_hint)
    if from_column is None:
        raise OpenRouterRequestError(f"Could not find source column: {from_hint}")
    if to_column is None:
        raise OpenRouterRequestError(f"Could not find destination column: {to_hint}")

    actual_from = locate_card_column(board, card_id)
    if actual_from is None:
        raise OpenRouterRequestError("Card not found in any column.")

    if actual_from.id != from_column.id:
        raise OpenRouterRequestError(
            f"Card is not in '{from_column.title}' (it is in '{actual_from.title}')."
        )

    next_board = board.model_copy(deep=True)
    for column in next_board.columns:
        if column.id == actual_from.id:
            column.cardIds = [cid for cid in column.cardIds if cid != card_id]
        if column.id == to_column.id:
            if card_id not in column.cardIds:
                column.cardIds = [*column.cardIds, card_id]

    return next_board


def build_kanban_ai_messages(*, board: Board, user_message: str, history: list[ChatMessage]) -> list[dict[str, str]]:
    board_json = json.dumps(board.model_dump(), ensure_ascii=False)
    system = (
        "You are assisting with a Kanban board JSON stored by the app.\n"
        "Answer questions using the board JSON when relevant.\n"
        "When you propose board changes, put the FULL updated board ONLY in board_update.\n"
        "reply must be a SHORT user-facing sentence (no embedded board JSON).\n"
        "Always include keys reply (string) and board_update (Board or null).\n"
        "Rules for board_update:\n"
        "- Use board_update=null when no database change is needed (questions, explanations).\n"
        "- If you change the board, board_update MUST be a FULL Board object: same columns.ids, "
        "same card ids, same cards objects — only move/edit by changing column.cardIds order "
        "and/or card title/details.\n"
        "- NEVER invent new card ids. NEVER duplicate a card id across columns.\n"
        "- Every card id in columns[*].cardIds MUST exist in cards, and every cards key MUST "
        "appear exactly once across all columns.\n"
        f"CURRENT_BOARD_JSON:\n{board_json}"
    )

    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    for turn in history:
        messages.append({"role": turn.role, "content": turn.content})
    messages.append({"role": "user", "content": user_message})
    return messages


def structured_output_schema() -> dict[str, Any]:
    return AiStructuredResponse.model_json_schema(mode="serialization")


def run_kanban_ai_turn(
    *,
    board: Board,
    user_message: str,
    history: list[ChatMessage],
) -> AiStructuredResponse:
    messages = build_kanban_ai_messages(
        board=board,
        user_message=user_message,
        history=history,
    )
    schema = structured_output_schema()

    max_tokens = int(os.environ.get("OPENROUTER_KANBAN_MAX_TOKENS", "1024"))

    def should_abort(error: OpenRouterRequestError) -> bool:
        text = str(error)
        return "HTTP 401" in text or "HTTP 403" in text or "HTTP 402" in text

    try:
        content = complete_openrouter_json_schema(
            messages=messages,
            schema=schema,
            max_tokens=max_tokens,
        )
    except OpenRouterRequestError as error:
        if should_abort(error):
            raise

        plain_messages = list(messages)
        plain_messages[0] = {
            "role": "system",
            "content": (
                plain_messages[0]["content"]
                + "\nReturn ONLY JSON with keys reply (string) and board_update "
                "(either null or a full Board object matching CURRENT_BOARD_JSON shape)."
            ),
        }
        try:
            content = complete_openrouter_plain_json(
                messages=plain_messages,
                max_tokens=max_tokens,
            )
        except OpenRouterRequestError as plain_error:
            if should_abort(plain_error):
                raise plain_error

            plain_messages[0] = {
                "role": "system",
                "content": (
                    plain_messages[0]["content"]
                    + "\nOutput must be a single JSON object only. No markdown."
                ),
            }
            try:
                content = complete_openrouter_plain_text_json(
                    messages=plain_messages,
                    max_tokens=max_tokens,
                )
            except OpenRouterRequestError:
                raise plain_error from None

    parsed = parse_json_object(content)
    parsed = normalize_ai_parsed_response(parsed)
    try:
        structured = AiStructuredResponse.model_validate(parsed)
    except ValidationError as error:
        raise OpenRouterRequestError(
            "AI structured response failed validation: "
            + json.dumps(error.errors(include_url=False), ensure_ascii=False)
        ) from error

    if structured.board_update is None:
        extracted = extract_board_json_from_text(structured.reply)
        if extracted is not None:
            try:
                candidate_board = Board.model_validate(extracted)
            except ValidationError as error:
                raise OpenRouterRequestError(
                    "AI embedded board JSON in reply failed validation: "
                    + json.dumps(error.errors(include_url=False), ensure_ascii=False)
                ) from error
            if candidate_board.model_dump() != board.model_dump():
                structured = AiStructuredResponse(
                    reply=structured.reply.strip().split("\n")[0][:500],
                    board_update=candidate_board,
                )

    if structured.board_update is None:
        moved = apply_move_by_title_instruction(board, user_message)
        if moved is not None and moved.model_dump() != board.model_dump():
            structured = AiStructuredResponse(
                reply=structured.reply,
                board_update=moved,
            )

    if structured.board_update is not None:
        integrity = board_integrity_errors(structured.board_update)
        if integrity:
            raise OpenRouterRequestError(
                "AI board_update failed integrity checks: " + "; ".join(integrity)
            )

    return structured
