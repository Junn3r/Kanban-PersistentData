# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Kanban board MVP: Next.js static frontend served by a FastAPI backend, packaged in a single Docker container. SQLite for persistence. OpenRouter for AI chat.

## Running the app

```powershell
# Start (Docker)
.\scripts\start.ps1

# Stop
.\scripts\stop.ps1
```

App runs at `http://localhost:8000/`. Login: `user` / `password`.

Optional `.env` in repo root:
```
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=openai/gpt-oss-20b:free
```

## Commands

**Backend**
```powershell
cd backend
uv run uvicorn app.main:app --reload   # dev server (port 8000)
uv run pytest                          # all tests
uv run pytest tests/test_foo.py::test_bar  # single test
```

**Frontend**
```powershell
cd frontend
npm run dev          # dev server (port 3000)
npm run build        # static export → out/
npm run test:unit    # vitest
npm run test:e2e     # playwright
npm run lint
```

**After frontend UI changes, before E2E tests:**
Build the frontend, copy `frontend/out/` into `backend/app/static/frontend/`, then restart the API or rebuild Docker.

## Architecture

```
pm/
  backend/
    app/
      main.py          # FastAPI routes + static file serving
      database.py      # SQLite init, read_board, replace_board
      schemas.py       # Pydantic models: Board, Column, Card
      ai.py            # OpenRouter client (config, errors, completion helpers)
      kanban_ai.py     # AI chat logic: deterministic shortcuts + OpenRouter fallback
      kanban_seed.py   # Initial board data for new users
      static/          # Served at /; frontend/index.html if built
    data/pm.sqlite3    # Mounted from host via docker-compose
    tests/
  frontend/
    src/
      app/             # Next.js app router (layout, page, globals)
      components/      # KanbanBoard, KanbanColumn, KanbanCard, LoginForm, AiChatSidebar, etc.
      lib/
        kanban.ts      # Pure board state logic (no React)
        api.ts         # fetch wrappers: readBoard, updateBoard, sendAiChat
    tests/             # Playwright e2e
```

**Request flow:**
Frontend (`/api/users/{username}/board`) → FastAPI → SQLite (board stored as JSON blob).

**AI flow:**
`POST /api/users/{username}/ai/chat` → `kanban_ai.py` tries deterministic regex move parsing first (no API call). If no match, calls OpenRouter with structured output schema, falls back to plain JSON, then plain text JSON. Board integrity is validated before any update is applied.

**Static serving:**
FastAPI mounts `backend/app/static/frontend/_next` and catches all routes to serve the Next.js SPA. The built `frontend/out/` must be copied there for the backend to serve the real UI (Docker does this automatically).

**Database:**
Two tables: `users` (id, username, password) and `boards` (user_id FK, board_json TEXT). Board is stored as a single JSON blob matching the `Board` Pydantic schema. Override path with `PM_DATABASE_PATH` env var (used by tests).

## Board schema

```python
Board(
  columns=[Column(id, title, cardIds=[...])],
  cards={"card-id": Card(id, title, details)}
)
```

Every `cardIds` entry must exist in `cards`; every `cards` key must appear exactly once across all `column.cardIds`. Validated by Pydantic on every read/write.

## Color scheme

- Accent Yellow: `#ecad0a`
- Blue Primary: `#209dd7`
- Purple Secondary: `#753991`
- Dark Navy: `#032147`
- Gray Text: `#888888`

## Coding standards

- Keep it simple. No over-engineering, no unnecessary defensive programming, no extra features.
- Identify root cause before fixing. Prove with evidence.
- No emojis anywhere.
