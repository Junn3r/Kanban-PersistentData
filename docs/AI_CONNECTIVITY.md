# AI Connectivity (OpenRouter) Check

This project uses OpenRouter with `OPENROUTER_API_KEY` from the root `.env`.

Optionally set `OPENROUTER_MODEL` (defaults to `openrouter/free`).

## Manual check (recommended)

- Ensure the container/app is running.
- Ensure your root `.env` contains `OPENROUTER_API_KEY=...`.
- Call the backend endpoint:

```bash
curl http://localhost:8000/api/ai/connectivity
```

Expected response (shape):

```json
{"model":"<OPENROUTER_MODEL>","answer":"4"}
```

If the key is missing, you should see:

- HTTP 503 with `detail: "OPENROUTER_API_KEY is not configured."`

## Live pytest check (optional)

There is an intentionally-skipped-by-default test that makes a real network call:

```bash
cd backend
set OPENROUTER_API_KEY=your_key_here
set PM_RUN_LIVE_AI_TESTS=1
uv run pytest -k live
```

Notes:
- The test is skipped unless `PM_RUN_LIVE_AI_TESTS` is set to `1` or `true`.
- This is to avoid accidental costs in CI or local test runs.
