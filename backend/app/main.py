from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.ai import (
    OPENROUTER_MODEL,
    OpenRouterConfigurationError,
    OpenRouterRequestError,
    run_connectivity_check,
)
from app.database import initialize_database, read_board, replace_board
from app.schemas import Board


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Project Management MVP", lifespan=lifespan)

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


@app.get("/{path:path}")
def read_static_frontend_file(path: str) -> FileResponse:
    frontend_file = FRONTEND_DIR / path
    if frontend_file.is_file():
        return FileResponse(frontend_file)
    if FRONTEND_INDEX.exists():
        return FileResponse(FRONTEND_INDEX)
    return FileResponse(SCAFFOLD_INDEX)
