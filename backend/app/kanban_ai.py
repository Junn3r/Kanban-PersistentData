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


def user_message_looks_spanish(message: str) -> bool:
    lower = message.lower()
    if any(ch in lower for ch in "áéíóúñ¿¡"):
        return True
    markers = (
        " la ",
        " el ",
        "mueve",
        "carta",
        "única",
        "unica",
        "columna",
        "contenedor",
        "desde",
        "hasta",
        " estás",
        "qué",
        "cuántas",
        "dónde",
    )
    return any(m in f" {lower} " for m in markers)


def confirm_deterministic_move_reply(user_message: str) -> str:
    if user_message_looks_spanish(user_message):
        return "Listo: actualicé el tablero."
    return "Done: board updated."


def parse_only_card_move_hints(message: str) -> tuple[str, str] | None:
    """
    Phrases like 'move the only card in Discovery to Backlog' or
    'mueve la única carta que está en discovery al container de backlog'.
    Accepts carte/tarjeta typos and 'que existe en' as well as 'que está en'.
    """
    text = message.strip()
    # carte = common typo; tarjeta = synonym
    cw = r"(?:carta|carte|tarjeta)"
    patterns = [
        re.compile(
            rf"mueve\s+(?:la\s+)?[uú]nica\s+{cw}\s+que\s+(?:está|esta|existe)\s+en\s+(.+?)\s+"
            r"(?:al|a)\s+(?:el\s+)?(?:container|contenedor|columna|column)?\s*(?:de\s+)?(.+?)\s*(?:\.|$)",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            rf"mueve\s+(?:la\s+)?[uú]nica\s+{cw}\s+en\s+(.+?)\s+"
            r"(?:al|a)\s+(?:el\s+)?(?:container|contenedor|columna|column)?\s*(?:de\s+)?(.+?)\s*(?:\.|$)",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            r"move\s+(?:the\s+)?only\s+card\s+(?:that\s+is\s+)?in\s+(.+?)\s+to\s+"
            r"(?:the\s+)?(?:container|column)?\s*(?:of\s+)?(.+?)\s*(?:\.|$)",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            r"move\s+(?:the\s+)?only\s+card\s+from\s+(.+?)\s+to\s+(.+?)\s*(?:\.|$)",
            re.IGNORECASE | re.DOTALL,
        ),
    ]
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            from_hint = match.group(1).strip().strip('"“”').rstrip(".,;:")
            to_hint = match.group(2).strip().strip('"“”').rstrip(".,;:")
            if from_hint and to_hint:
                return (from_hint, to_hint)
    return None


def apply_only_card_column_move(board: Board, message: str) -> Board | None:
    hints = parse_only_card_move_hints(message)
    if hints is None:
        return None

    from_hint, to_hint = hints
    from_column = find_column_by_hint(board, from_hint)
    to_column = find_column_by_hint(board, to_hint)
    if from_column is None:
        raise OpenRouterRequestError(f"No encuentro la columna origen: {from_hint}")
    if to_column is None:
        raise OpenRouterRequestError(f"No encuentro la columna destino: {to_hint}")
    if from_column.id == to_column.id:
        return board.model_copy(deep=True)

    count = len(from_column.cardIds)
    if count == 0:
        raise OpenRouterRequestError(f"No hay cartas en '{from_column.title}'.")
    if count > 1:
        raise OpenRouterRequestError(
            f"Hay {count} cartas en '{from_column.title}'. Di el título de la carta o deja una sola carta ahí."
        )

    card_id = from_column.cardIds[0]
    next_board = board.model_copy(deep=True)
    for column in next_board.columns:
        if column.id == from_column.id:
            column.cardIds = [cid for cid in column.cardIds if cid != card_id]
        if column.id == to_column.id:
            if card_id not in column.cardIds:
                column.cardIds = [*column.cardIds, card_id]

    return next_board


def splice_card_to_column(board: Board, card_id: str, source_column_id: str, dest_column_id: str) -> Board:
    next_board = board.model_copy(deep=True)
    for column in next_board.columns:
        if column.id == source_column_id:
            column.cardIds = [cid for cid in column.cardIds if cid != card_id]
        if column.id == dest_column_id:
            if card_id not in column.cardIds:
                column.cardIds = [*column.cardIds, card_id]
    return next_board


def move_card_by_title_to_column_hint(board: Board, card_query: str, to_hint: str) -> Board:
    """Move the unique matching card to the destination column (any current column)."""
    candidates = find_cards_by_title_query(board, card_query)
    if not candidates:
        raise OpenRouterRequestError(f"No card title matched: {card_query}")
    if len(candidates) > 1:
        raise OpenRouterRequestError(
            "Multiple cards matched the title. Be more specific."
        )

    card_id = candidates[0][0]
    to_column = find_column_by_hint(board, to_hint)
    if to_column is None:
        raise OpenRouterRequestError(f"Could not find destination column: {to_hint}")

    actual_from = locate_card_column(board, card_id)
    if actual_from is None:
        raise OpenRouterRequestError("Card not found in any column.")

    return splice_card_to_column(board, card_id, actual_from.id, to_column.id)


def apply_la_carta_container_shortcuts(board: Board, text: str) -> Board | None:
    """
    Short phrases without naming the card:
    - mueve la carta del container de ORIGEN al container de DESTINO (solo si hay una carta en ORIGEN)
    - mueve la carta al container de DESTINO (solo si hay una sola carta en todo el tablero)
    """
    # Spanish: del/de/desde ... al ...
    pat_from_to = re.compile(
        r"mueve\s+la\s+carta\s+(?:del|desde)\s+(?:el\s+)?(?:container|contenedor|columna|column)\s+(?:de\s+)?(.+?)\s+"
        r"(?:al|a)\s+(?:el\s+)?(?:container|contenedor|columna|column)?\s*(?:de\s+)?(.+?)\s*(?:\.|$)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pat_from_to.search(text)
    if match:
        from_hint = match.group(1).strip().rstrip(".,;:")
        to_hint = match.group(2).strip().rstrip(".,;:")
        from_col = find_column_by_hint(board, from_hint)
        to_col = find_column_by_hint(board, to_hint)
        if from_col is None:
            raise OpenRouterRequestError(f"No encuentro la columna origen: {from_hint}")
        if to_col is None:
            raise OpenRouterRequestError(f"No encuentro la columna destino: {to_hint}")
        if len(from_col.cardIds) != 1:
            raise OpenRouterRequestError(
                f"En «{from_col.title}» hay {len(from_col.cardIds)} cartas; "
                "di el título de la carta o deja solo una en esa columna."
            )
        card_id = from_col.cardIds[0]
        return splice_card_to_column(board, card_id, from_col.id, to_col.id)

    # Spanish: solo destino — requiere una única carta en el tablero
    pat_to_only = re.compile(
        r"mueve\s+la\s+carta\s+al\s+(?:el\s+)?(?:container|contenedor|columna|column)\s+(?:de\s+)?(.+?)\s*(?:\.|$)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pat_to_only.search(text)
    if match:
        to_hint = match.group(1).strip().rstrip(".,;:")
        to_col = find_column_by_hint(board, to_hint)
        if to_col is None:
            raise OpenRouterRequestError(f"No encuentro la columna destino: {to_hint}")
        all_ids = [cid for col in board.columns for cid in col.cardIds]
        if len(all_ids) != 1:
            return None
        card_id = all_ids[0]
        actual_from = locate_card_column(board, card_id)
        if actual_from is None:
            return None
        return splice_card_to_column(board, card_id, actual_from.id, to_col.id)

    # English: from … to …
    pat_en_from_to = re.compile(
        r"move\s+(?:the\s+)?card\s+from\s+(?:the\s+)?(?:container|column)?\s*(?:of\s+)?(.+?)\s+"
        r"to\s+(?:the\s+)?(?:container|column)?\s*(?:of\s+)?(.+?)\s*(?:\.|$)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pat_en_from_to.search(text)
    if match:
        from_hint = match.group(1).strip().rstrip(".,;:")
        to_hint = match.group(2).strip().rstrip(".,;:")
        from_col = find_column_by_hint(board, from_hint)
        to_col = find_column_by_hint(board, to_hint)
        if from_col is None or to_col is None:
            return None
        if len(from_col.cardIds) != 1:
            return None
        card_id = from_col.cardIds[0]
        return splice_card_to_column(board, card_id, from_col.id, to_col.id)

    pat_en_to_only = re.compile(
        r"move\s+(?:the\s+)?card\s+to\s+(?:the\s+)?(?:container|column)?\s*(?:of\s+)?(.+?)\s*(?:\.|$)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pat_en_to_only.search(text)
    if match:
        to_hint = match.group(1).strip().rstrip(".,;:")
        to_col = find_column_by_hint(board, to_hint)
        if to_col is None:
            return None
        all_ids = [cid for col in board.columns for cid in col.cardIds]
        if len(all_ids) != 1:
            return None
        card_id = all_ids[0]
        actual_from = locate_card_column(board, card_id)
        if actual_from is None:
            return None
        return splice_card_to_column(board, card_id, actual_from.id, to_col.id)

    return None


def apply_move_by_title_instruction(board: Board, message: str) -> Board | None:
    text = message.strip()

    shortcut = apply_la_carta_container_shortcuts(board, text)
    if shortcut is not None:
        return shortcut

    dest_tail = (
        r"(?:al|a)\s+(?:el\s+)?(?:container|contenedor|columna|column)?\s*(?:de\s+)?(.+?)\s*(?:\.|$)"
    )

    # "mueve la carta TITLE al ... COLUMN"
    la_carta = re.compile(
        rf"mueve\s+la\s+carta\s+[\"“]?(.+?)[\"”]?\s+{dest_tail}",
        re.IGNORECASE | re.DOTALL,
    )
    match = la_carta.search(text)
    if match:
        return move_card_by_title_to_column_hint(board, match.group(1).strip(), match.group(2).strip())

    # "mueve TITLE al ... COLUMN" (not "mueve la única carta ...")
    if not re.match(r"mueve\s+la\s+[uú]nica\s+carta\b", text, re.IGNORECASE):
        simple = re.compile(
            rf"mueve\s+(.+?)\s+{dest_tail}",
            re.IGNORECASE | re.DOTALL,
        )
        match = simple.search(text)
        if match:
            card_query = match.group(1).strip().strip("\"“”")
            if re.fullmatch(r"la\s+carta", card_query, re.IGNORECASE):
                pass
            elif re.fullmatch(r"the\s+card", card_query, re.IGNORECASE):
                pass
            elif not re.match(r"^la\s+[uú]nica\s+carta\b", card_query, re.IGNORECASE):
                return move_card_by_title_to_column_hint(board, card_query, match.group(2).strip())

    # English: move "TITLE" to COLUMN / move card TITLE to COLUMN
    en_move = re.compile(
        r"move\s+(?:the\s+)?card\s+[\"“]?(.+?)[\"”]?\s+to\s+(?:the\s+)?(?:container|column)?\s*(?:of\s+)?(.+?)\s*(?:\.|$)",
        re.IGNORECASE | re.DOTALL,
    )
    match = en_move.search(text)
    if match:
        return move_card_by_title_to_column_hint(board, match.group(1).strip(), match.group(2).strip())

    en_move_bare = re.compile(
        r"move\s+[\"“]?(.+?)[\"”]?\s+to\s+(?:the\s+)?(?:container|column)?\s*(?:of\s+)?(.+?)\s*(?:\.|$)",
        re.IGNORECASE | re.DOTALL,
    )
    match = en_move_bare.search(text)
    if match:
        q = match.group(1).strip()
        if not re.match(r"^the\s+only\s+card\b", q, re.IGNORECASE):
            return move_card_by_title_to_column_hint(board, q, match.group(2).strip())

    # "mueve ... desde COLUMN ... hasta/al COLUMN" (must match stated source column)
    pattern = re.compile(
        r"mueve\s+(?:la\s+)?(?:carta\s+)?[\"“]?(.+?)[\"”]?\s+"
        r"desde\s+(?:el\s+)?(?:container|contenedor|columna|column)\s+(.+?)\s+"
        r"(?:hasta|al|a)\s+(?:el\s+)?(?:container|contenedor|columna|column)\s+(.+)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(text)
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

    return splice_card_to_column(board, card_id, actual_from.id, to_column.id)


def build_kanban_ai_messages(*, board: Board, user_message: str, history: list[ChatMessage]) -> list[dict[str, str]]:
    board_json = json.dumps(board.model_dump(), ensure_ascii=False)
    system = (
        "You are assisting with a Kanban board JSON stored by the app.\n"
        "Answer questions using the board JSON when relevant.\n"
        "Reply in the SAME language as the user's latest message "
        "(Spanish if they wrote in Spanish, English if they wrote in English).\n"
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
    # Simple move phrases are resolved locally (no OpenRouter round-trip → much faster).
    fast_move = apply_only_card_column_move(board, user_message)
    if fast_move is None:
        fast_move = apply_move_by_title_instruction(board, user_message)
    if fast_move is not None and fast_move.model_dump() != board.model_dump():
        integrity = board_integrity_errors(fast_move)
        if integrity:
            raise OpenRouterRequestError(
                "Board update failed integrity checks: " + "; ".join(integrity)
            )
        return AiStructuredResponse(
            reply=confirm_deterministic_move_reply(user_message),
            board_update=fast_move,
        )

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

    try:
        parsed = parse_json_object(content)
    except OpenRouterRequestError:
        # Models sometimes return prose or reasoning text (especially in Spanish) instead of JSON;
        # deterministic column moves can still run from the user's message.
        parsed = {"reply": (content or "").strip() or "OK.", "board_update": None}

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
        moved = apply_only_card_column_move(board, user_message)
        if moved is None:
            moved = apply_move_by_title_instruction(board, user_message)
        if moved is not None and moved.model_dump() != board.model_dump():
            structured = AiStructuredResponse(
                reply=confirm_deterministic_move_reply(user_message),
                board_update=moved,
            )

    if structured.board_update is not None:
        integrity = board_integrity_errors(structured.board_update)
        if integrity:
            raise OpenRouterRequestError(
                "AI board_update failed integrity checks: " + "; ".join(integrity)
            )

    return structured
