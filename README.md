## Project Management MVP

Kanban board (Next.js static build) served by a FastAPI backend in a single Docker container.

### Requirements
- Docker Desktop (with `docker compose`)

### Quick start (Docker)
From the repository root:

```powershell
.\scripts\start.ps1
```

Open:
- `http://localhost:8000/`

Login:
- Username: `user`
- Password: `password`

Stop:

```powershell
.\scripts\stop.ps1
```

### Environment variables (optional)
This project reads a root `.env` file (optional).

Create `.env` in the repo root if you want AI connectivity:

```env
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=openai/gpt-oss-20b:free
```

### Data persistence
SQLite is stored on your machine at:
- `backend/data/pm.sqlite3`

This survives container restarts because `docker-compose.yml` mounts `./backend/data` into the container.

If you delete `backend/data/`, the database will be recreated.

### AI connectivity check (optional)
If `OPENROUTER_API_KEY` is configured, you can test:
- `http://localhost:8000/api/ai/connectivity`

Expected response shape:

```json
{"model":"<OPENROUTER_MODEL>","answer":"4"}
```