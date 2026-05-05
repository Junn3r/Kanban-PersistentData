# Database Approach

The MVP will use a local SQLite database. The database must be created automatically if it does not exist.

## Goals

- Support the hardcoded MVP login user: `user` / `password`.
- Keep one Kanban board per user for the MVP.
- Store the Kanban board as JSON so the backend can persist the same shape the frontend already uses.
- Keep the schema simple while allowing multiple users later.

## Database File

Use this path inside the container:

```text
/app/data/pm.sqlite3
```

For local development outside Docker, the backend can use:

```text
backend/data/pm.sqlite3
```

The `data/` directory should be created by the backend if missing. The database file should not be committed.

## Schema

```sql
CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE,
  password TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE boards (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE,
  board_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
```

## Seed Data

When the database is first created, insert one user:

```text
username: user
password: password
```

Then create that user's board from the same initial Kanban data currently defined in `frontend/src/lib/kanban.ts`.

The password is intentionally plain text for the MVP because the project uses a hardcoded local-only sign in. If real auth is added later, password storage should be replaced with hashing and sessions.

## Board JSON Shape

The `boards.board_json` value should match the frontend `BoardData` type:

```json
{
  "columns": [
    {
      "id": "col-backlog",
      "title": "Backlog",
      "cardIds": ["card-1", "card-2"]
    }
  ],
  "cards": {
    "card-1": {
      "id": "card-1",
      "title": "Align roadmap themes",
      "details": "Draft quarterly themes with impact statements and metrics."
    }
  }
}
```

Validation rules:

- `columns` must be an array.
- Each column must include `id`, `title`, and `cardIds`.
- `cards` must be an object keyed by card id.
- Every card id listed in `cardIds` must exist in `cards`.
- Every card object must include `id`, `title`, and `details`.

## API Implications

Part 6 should add backend functions that:

- Open the SQLite database.
- Create tables if missing.
- Ensure the default MVP user exists.
- Ensure the default board exists for the MVP user.
- Read one board by username.
- Replace one board by username after validating the JSON payload.

## Future Migration Path

If the app later needs search, activity history, per-card permissions, or reporting, the JSON board can be migrated into normalized tables:

- `columns`
- `cards`
- `card_positions`
- `activity_events`

For the MVP, JSON storage avoids unnecessary complexity and keeps the frontend/backend contract direct.
