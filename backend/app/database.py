import os
import sqlite3
from pathlib import Path

from app.kanban_seed import INITIAL_BOARD
from app.schemas import Board

DEFAULT_USERNAME = "user"
DEFAULT_PASSWORD = "password"


def get_database_path() -> Path:
    configured_path = os.environ.get("PM_DATABASE_PATH")
    if configured_path:
        return Path(configured_path)

    return Path(__file__).resolve().parents[1] / "data" / "pm.sqlite3"


def connect() -> sqlite3.Connection:
    database_path = get_database_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database() -> None:
    with connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              username TEXT NOT NULL UNIQUE,
              password TEXT NOT NULL,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS boards (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER NOT NULL UNIQUE,
              board_json TEXT NOT NULL,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )
        ensure_default_user_and_board(connection)


def ensure_default_user_and_board(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        INSERT INTO users (username, password)
        VALUES (?, ?)
        ON CONFLICT(username) DO NOTHING
        """,
        (DEFAULT_USERNAME, DEFAULT_PASSWORD),
    )

    user = connection.execute(
        "SELECT id FROM users WHERE username = ?",
        (DEFAULT_USERNAME,),
    ).fetchone()

    if user is None:
        return

    connection.execute(
        """
        INSERT INTO boards (user_id, board_json)
        VALUES (?, ?)
        ON CONFLICT(user_id) DO NOTHING
        """,
        (user["id"], INITIAL_BOARD.model_dump_json()),
    )


def read_board(username: str) -> Board | None:
    with connect() as connection:
        row = connection.execute(
            """
            SELECT boards.board_json
            FROM boards
            JOIN users ON users.id = boards.user_id
            WHERE users.username = ?
            """,
            (username,),
        ).fetchone()

    if row is None:
        return None

    return Board.model_validate_json(row["board_json"])


def replace_board(username: str, board: Board) -> Board | None:
    with connect() as connection:
        user = connection.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,),
        ).fetchone()

        if user is None:
            return None

        result = connection.execute(
            """
            UPDATE boards
            SET board_json = ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (board.model_dump_json(), user["id"]),
        )

        if result.rowcount == 0:
            return None

    return board
