from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.ai import (
    OPENROUTER_MODEL,
    OpenRouterConfigurationError,
    OpenRouterRequestError,
    run_connectivity_check,
)
from app.auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    CurrentUser,
    create_session_token,
    get_current_user_from_request,
    verify_password,
)
from app.database import (
    create_board,
    create_user,
    delete_board,
    get_board_by_id,
    get_user_by_username,
    initialize_database,
    list_boards_for_user,
    read_board,
    replace_board,
    update_board,
)
from app.kanban_ai import AiChatRequest, run_kanban_ai_turn
from app.schemas import (
    Board,
    BoardCreate,
    BoardSummary,
    BoardUpdate,
    LoginRequest,
    UserCreate,
    UserPublic,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Project Management MVP", lifespan=lifespan)


class AiChatResponse(BaseModel):
    reply: str
    board_changed: bool
    board: Board


class BoardWithMeta(BaseModel):
    id: int
    title: str
    board: Board
    created_at: str
    updated_at: str


STATIC_DIR = Path(__file__).parent / "static"
SCAFFOLD_INDEX = STATIC_DIR / "index.html"
FRONTEND_DIR = STATIC_DIR / "frontend"
FRONTEND_INDEX = FRONTEND_DIR / "index.html"
FRONTEND_ASSETS_DIR = FRONTEND_DIR / "_next"

if FRONTEND_ASSETS_DIR.exists():
    app.mount(
        "/_next",
        StaticFiles(directory=FRONTEND_ASSETS_DIR),
        name="next-assets",
    )


@app.get("/")
def read_index() -> FileResponse:
    if FRONTEND_INDEX.exists():
        return FileResponse(FRONTEND_INDEX)
    return FileResponse(SCAFFOLD_INDEX)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/message")
def read_message() -> dict[str, str]:
    return {"message": "Hello from FastAPI"}


# ----------------- Auth -----------------


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/",
    )


def _public_user(user: dict | CurrentUser) -> UserPublic:
    if isinstance(user, CurrentUser):
        return UserPublic(id=user.id, username=user.username, display_name=user.display_name)
    return UserPublic(
        id=user["id"],
        username=user["username"],
        display_name=user.get("display_name") or user["username"],
        email=user.get("email"),
    )


@app.post("/api/auth/register", status_code=201)
def register_user(body: UserCreate, response: Response) -> UserPublic:
    try:
        created = create_user(
            username=body.username,
            password=body.password,
            display_name=body.display_name,
            email=body.email,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    # Seed a default board so the new user lands somewhere useful.
    create_board(user_id=created["id"], title="My Board")

    token = create_session_token(created["id"])
    _set_session_cookie(response, token)
    return _public_user(created)


@app.post("/api/auth/login")
def login_user(body: LoginRequest, response: Response) -> UserPublic:
    record = get_user_by_username(body.username.strip().lower())
    if record is None or not verify_password(body.password, record.get("password_hash") or ""):
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    token = create_session_token(record["id"])
    _set_session_cookie(response, token)
    return _public_user(record)


@app.post("/api/auth/logout")
def logout_user(response: Response) -> dict[str, bool]:
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def read_me(current: CurrentUser = Depends(get_current_user_from_request)) -> UserPublic:
    return _public_user(current)


# ----------------- Boards (authenticated) -----------------


def _board_summary(row: dict) -> BoardSummary:
    board = Board.model_validate_json(row["board_json"])
    return BoardSummary(
        id=row["id"],
        title=row["title"],
        column_count=len(board.columns),
        card_count=len(board.cards),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _board_with_meta(row: dict) -> BoardWithMeta:
    return BoardWithMeta(
        id=row["id"],
        title=row["title"],
        board=Board.model_validate_json(row["board_json"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _require_board(board_id: int, current: CurrentUser) -> dict:
    row = get_board_by_id(board_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Board not found.")
    if row["user_id"] != current.id:
        raise HTTPException(status_code=403, detail="You do not own this board.")
    return row


@app.get("/api/boards")
def list_boards(
    current: CurrentUser = Depends(get_current_user_from_request),
) -> list[BoardSummary]:
    return [_board_summary(row) for row in list_boards_for_user(current.id)]


@app.post("/api/boards", status_code=201)
def create_board_for_user(
    body: BoardCreate,
    current: CurrentUser = Depends(get_current_user_from_request),
) -> BoardWithMeta:
    row = create_board(user_id=current.id, title=body.title.strip(), board=body.board)
    return _board_with_meta(row)


@app.get("/api/boards/{board_id}")
def read_board_by_id(
    board_id: int,
    current: CurrentUser = Depends(get_current_user_from_request),
) -> BoardWithMeta:
    row = _require_board(board_id, current)
    return _board_with_meta(row)


@app.put("/api/boards/{board_id}")
def update_board_by_id(
    board_id: int,
    body: BoardUpdate,
    current: CurrentUser = Depends(get_current_user_from_request),
) -> BoardWithMeta:
    _require_board(board_id, current)
    if body.title is None and body.board is None:
        raise HTTPException(status_code=422, detail="No fields to update.")
    updated = update_board(
        board_id=board_id,
        title=body.title.strip() if body.title is not None else None,
        board=body.board,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Board not found.")
    return _board_with_meta(updated)


@app.delete("/api/boards/{board_id}", status_code=204)
def delete_board_by_id(
    board_id: int,
    current: CurrentUser = Depends(get_current_user_from_request),
) -> Response:
    _require_board(board_id, current)
    delete_board(board_id)
    return Response(status_code=204)


@app.post("/api/boards/{board_id}/ai/chat")
def chat_with_ai_on_board(
    board_id: int,
    body: AiChatRequest,
    current: CurrentUser = Depends(get_current_user_from_request),
) -> AiChatResponse:
    row = _require_board(board_id, current)
    current_board = Board.model_validate_json(row["board_json"])

    try:
        structured = run_kanban_ai_turn(
            board=current_board,
            user_message=body.message,
            history=body.history,
        )
    except OpenRouterConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except OpenRouterRequestError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    if structured.board_update is None or structured.board_update.model_dump() == current_board.model_dump():
        return AiChatResponse(reply=structured.reply, board_changed=False, board=current_board)

    updated_row = update_board(board_id=board_id, board=structured.board_update)
    if updated_row is None:
        raise HTTPException(status_code=404, detail="Board not found.")
    return AiChatResponse(
        reply=structured.reply,
        board_changed=True,
        board=Board.model_validate_json(updated_row["board_json"]),
    )


# ----------------- Legacy single-board endpoints (default user) -----------------


@app.get("/api/users/{username}/board")
def get_user_board(username: str) -> Board:
    board = read_board(username)
    if board is None:
        raise HTTPException(status_code=404, detail="User board not found.")
    return board


@app.put("/api/users/{username}/board")
def update_user_board(username: str, board: Board) -> Board:
    updated_board = replace_board(username, board)
    if updated_board is None:
        raise HTTPException(status_code=404, detail="User board not found.")
    return updated_board


@app.get("/api/ai/connectivity")
def check_ai_connectivity() -> dict[str, str]:
    try:
        answer = run_connectivity_check()
    except OpenRouterConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except OpenRouterRequestError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return {
        "model": OPENROUTER_MODEL,
        "answer": answer,
    }


@app.post("/api/users/{username}/ai/chat")
def chat_with_ai(username: str, body: AiChatRequest) -> AiChatResponse:
    board = read_board(username)
    if board is None:
        raise HTTPException(status_code=404, detail="User board not found.")

    try:
        structured = run_kanban_ai_turn(
            board=board,
            user_message=body.message,
            history=body.history,
        )
    except OpenRouterConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except OpenRouterRequestError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    if structured.board_update is None:
        return AiChatResponse(reply=structured.reply, board_changed=False, board=board)

    if structured.board_update.model_dump() == board.model_dump():
        return AiChatResponse(reply=structured.reply, board_changed=False, board=board)

    updated = replace_board(username, structured.board_update)
    if updated is None:
        raise HTTPException(status_code=404, detail="User board not found.")

    return AiChatResponse(reply=structured.reply, board_changed=True, board=updated)


@app.get("/{path:path}")
def read_static_frontend_file(path: str) -> FileResponse:
    resolved = (FRONTEND_DIR / path).resolve()
    if not str(resolved).startswith(str(FRONTEND_DIR.resolve())):
        raise HTTPException(status_code=404)
    if resolved.is_file():
        return FileResponse(resolved)
    if FRONTEND_INDEX.exists():
        return FileResponse(FRONTEND_INDEX)
    return FileResponse(SCAFFOLD_INDEX)
