"""SQLite persistence with multi-user, multi-board support.

Schema (v2):

    users(id, username UNIQUE, password_hash, display_name, email, created_at, updated_at)
    boards(id, user_id, title, board_json, created_at, updated_at)
    schema_meta(key UNIQUE, value)

A migration runs automatically on startup that:
- adds the new columns to ``users`` if missing,
- hashes legacy plaintext passwords,
- drops the unique constraint on ``boards.user_id`` so a user can own many boards,
- backfills ``boards.title`` with "My Board" when missing.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Optional

from app.auth import hash_password
from app.kanban_seed import INITIAL_BOARD
from app.schemas import Board

DEFAULT_USERNAME = "user"
DEFAULT_PASSWORD = "password"
DEFAULT_BOARD_TITLE = "My Board"
SCHEMA_VERSION = "2"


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


def _table_columns(connection: sqlite3.Connection, table: str) -> set[str]:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return {row[1] for row in rows}


def _existing_tables(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    return {row[0] for row in rows}


def _get_meta(connection: sqlite3.Connection, key: str) -> Optional[str]:
    row = connection.execute(
        "SELECT value FROM schema_meta WHERE key = ?", (key,)
    ).fetchone()
    return row[0] if row else None


def _set_meta(connection: sqlite3.Connection, key: str, value: str) -> None:
    connection.execute(
        """
        INSERT INTO schema_meta(key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (key, value),
    )


def initialize_database() -> None:
    with connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS schema_meta (
              key TEXT PRIMARY KEY,
              value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              username TEXT NOT NULL UNIQUE,
              password TEXT,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS boards (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER NOT NULL,
              board_json TEXT NOT NULL,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )
        _migrate_to_v2(connection)
        ensure_default_user_and_board(connection)


def _migrate_to_v2(connection: sqlite3.Connection) -> None:
    user_cols = _table_columns(connection, "users")

    if "password_hash" not in user_cols:
        connection.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
    if "display_name" not in user_cols:
        connection.execute("ALTER TABLE users ADD COLUMN display_name TEXT")
    if "email" not in user_cols:
        connection.execute("ALTER TABLE users ADD COLUMN email TEXT")

    rows = connection.execute(
        "SELECT id, username, password, password_hash, display_name FROM users"
    ).fetchall()
    for row in rows:
        updates: list[str] = []
        params: list[object] = []
        if not row["password_hash"]:
            plaintext = row["password"] or DEFAULT_PASSWORD
            updates.append("password_hash = ?")
            params.append(hash_password(plaintext))
        if not row["display_name"]:
            updates.append("display_name = ?")
            params.append(row["username"])
        if updates:
            params.append(row["id"])
            connection.execute(
                f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params
            )

    board_cols = _table_columns(connection, "boards")
    if "title" not in board_cols:
        connection.execute(
            "ALTER TABLE boards ADD COLUMN title TEXT NOT NULL DEFAULT 'My Board'"
        )

    # Determine whether the original UNIQUE(user_id) constraint is still in place,
    # then rebuild the table without it.
    needs_rebuild = False
    indexes = connection.execute("PRAGMA index_list('boards')").fetchall()
    for index in indexes:
        if index["unique"] == 1:
            index_info = connection.execute(
                f"PRAGMA index_info('{index['name']}')"
            ).fetchall()
            cols = {info["name"] for info in index_info}
            if cols == {"user_id"}:
                needs_rebuild = True
                break

    if needs_rebuild:
        connection.executescript(
            """
            CREATE TABLE boards_new (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER NOT NULL,
              title TEXT NOT NULL DEFAULT 'My Board',
              board_json TEXT NOT NULL,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            INSERT INTO boards_new (id, user_id, title, board_json, created_at, updated_at)
              SELECT id, user_id, COALESCE(title, 'My Board'), board_json, created_at, updated_at FROM boards;
            DROP TABLE boards;
            ALTER TABLE boards_new RENAME TO boards;
            CREATE INDEX IF NOT EXISTS idx_boards_user_id ON boards(user_id);
            """
        )
    else:
        connection.execute("CREATE INDEX IF NOT EXISTS idx_boards_user_id ON boards(user_id)")

    _set_meta(connection, "schema_version", SCHEMA_VERSION)


def ensure_default_user_and_board(connection: sqlite3.Connection) -> None:
    existing = connection.execute(
        "SELECT id FROM users WHERE username = ?", (DEFAULT_USERNAME,)
    ).fetchone()

    if existing is None:
        connection.execute(
            """
            INSERT INTO users (username, password_hash, display_name)
            VALUES (?, ?, ?)
            """,
            (DEFAULT_USERNAME, hash_password(DEFAULT_PASSWORD), "Default User"),
        )

    user = connection.execute(
        "SELECT id FROM users WHERE username = ?", (DEFAULT_USERNAME,)
    ).fetchone()
    if user is None:
        return

    has_board = connection.execute(
        "SELECT 1 FROM boards WHERE user_id = ? LIMIT 1", (user["id"],)
    ).fetchone()
    if not has_board:
        connection.execute(
            """
            INSERT INTO boards (user_id, title, board_json)
            VALUES (?, ?, ?)
            """,
            (user["id"], DEFAULT_BOARD_TITLE, INITIAL_BOARD.model_dump_json()),
        )


# ---------- User CRUD ----------


def create_user(
    *, username: str, password: str, display_name: Optional[str] = None,
    email: Optional[str] = None,
) -> dict:
    with connect() as connection:
        try:
            connection.execute(
                """
                INSERT INTO users (username, password_hash, display_name, email)
                VALUES (?, ?, ?, ?)
                """,
                (
                    username,
                    hash_password(password),
                    display_name or username,
                    email,
                ),
            )
        except sqlite3.IntegrityError as error:
            raise ValueError("username already exists") from error
        row = connection.execute(
            "SELECT id, username, display_name, email FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    return dict(row)


def get_user_by_username(username: str) -> Optional[dict]:
    with connect() as connection:
        row = connection.execute(
            """
            SELECT id, username, password_hash, display_name, email
            FROM users WHERE username = ?
            """,
            (username,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> Optional[dict]:
    with connect() as connection:
        row = connection.execute(
            "SELECT id, username, display_name, email FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


# ---------- Board CRUD ----------


def list_boards_for_user(user_id: int) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT id, title, board_json, created_at, updated_at
            FROM boards WHERE user_id = ?
            ORDER BY id
            """,
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_board_by_id(board_id: int) -> Optional[dict]:
    with connect() as connection:
        row = connection.execute(
            """
            SELECT id, user_id, title, board_json, created_at, updated_at
            FROM boards WHERE id = ?
            """,
            (board_id,),
        ).fetchone()
    return dict(row) if row else None


def create_board(
    *,
    user_id: int,
    title: str,
    board: Optional[Board] = None,
) -> dict:
    initial = board or INITIAL_BOARD
    with connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO boards (user_id, title, board_json)
            VALUES (?, ?, ?)
            """,
            (user_id, title, initial.model_dump_json()),
        )
        row = connection.execute(
            """
            SELECT id, user_id, title, board_json, created_at, updated_at
            FROM boards WHERE id = ?
            """,
            (cursor.lastrowid,),
        ).fetchone()
    return dict(row)


def update_board(
    *,
    board_id: int,
    title: Optional[str] = None,
    board: Optional[Board] = None,
) -> Optional[dict]:
    if title is None and board is None:
        return get_board_by_id(board_id)
    updates: list[str] = []
    params: list[object] = []
    if title is not None:
        updates.append("title = ?")
        params.append(title)
    if board is not None:
        updates.append("board_json = ?")
        params.append(board.model_dump_json())
    updates.append("updated_at = CURRENT_TIMESTAMP")
    params.append(board_id)
    with connect() as connection:
        result = connection.execute(
            f"UPDATE boards SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        if result.rowcount == 0:
            return None
        row = connection.execute(
            """
            SELECT id, user_id, title, board_json, created_at, updated_at
            FROM boards WHERE id = ?
            """,
            (board_id,),
        ).fetchone()
    return dict(row) if row else None


def delete_board(board_id: int) -> bool:
    with connect() as connection:
        result = connection.execute("DELETE FROM boards WHERE id = ?", (board_id,))
    return result.rowcount > 0


# ---------- Legacy single-board accessors (backward compatibility) ----------


def read_board(username: str) -> Optional[Board]:
    """Return the first board owned by ``username``, for legacy callers."""
    user = get_user_by_username(username)
    if user is None:
        return None
    boards = list_boards_for_user(user["id"])
    if not boards:
        return None
    return Board.model_validate_json(boards[0]["board_json"])


def replace_board(username: str, board: Board) -> Optional[Board]:
    user = get_user_by_username(username)
    if user is None:
        return None
    boards = list_boards_for_user(user["id"])
    if not boards:
        return None
    updated = update_board(board_id=boards[0]["id"], board=board)
    if updated is None:
        return None
    return Board.model_validate_json(updated["board_json"])
