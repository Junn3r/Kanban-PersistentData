# Backend Notes

This folder contains the FastAPI backend for the Project Management MVP.

## Current Stack

- Python
- FastAPI
- Uvicorn
- Pytest
- `uv` for dependency management in Docker

## Structure

- `app/main.py` defines the FastAPI application, health endpoint, example API endpoint, and static HTML serving.
- `app/database.py` owns SQLite initialization, seed data creation, and board persistence.
- `app/schemas.py` defines the Pydantic board models and board validation.
- `app/kanban_seed.py` contains the default board used for new MVP databases.
- `app/static/index.html` is the temporary scaffold page used before the real frontend is served.
- `tests/test_main.py` covers scaffold endpoints, database creation, board reads, board writes, and invalid board payloads.
- `pyproject.toml` defines backend dependencies and pytest configuration.

## Commands

Run from this `backend/` directory:

```bash
uv run pytest
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Implementation Guidance

- Keep the backend simple and focused on the current MVP phase.
- Keep SQLite data in `backend/data/` for local Docker runs. This directory is ignored by git.
- Do not add authentication or AI behavior before the approved plan reaches those parts.
- Keep secrets in the root `.env` and never log them.
