# Project Management MVP Plan

This plan breaks the MVP into approval checkpoints. Complete one part at a time, verify its tests and success criteria, then ask the user for approval before moving to the next part.

## Part 1: Plan

- [x] Expand this document into a detailed implementation plan.
- [x] Add checklist items for every later project phase.
- [x] Add tests and success criteria for every later project phase.
- [x] Create `frontend/AGENTS.md` describing the existing frontend.
- [x] Ask the user to review and approve this plan before Part 2 starts.

Tests:
- [x] Documentation-only review confirms the plan covers frontend, backend, Docker, auth, database, persistence, AI connectivity, and AI chat.
- [x] Documentation-only review confirms `frontend/AGENTS.md` matches the current frontend structure.

Success criteria:
- The user can understand the project order without reading code.
- The user explicitly approves moving to Part 2.

## Part 2: Scaffolding

- [x] Add Docker infrastructure for running the local MVP in one container.
- [x] Scaffold `backend/` as a FastAPI app managed with `uv`.
- [x] Add a backend health endpoint.
- [x] Configure FastAPI to serve example static HTML at `/`.
- [x] Add a simple API endpoint that the example static page calls.
- [x] Add start and stop scripts for Windows, macOS, and Linux in `scripts/`.
- [x] Keep environment configuration compatible with a root `.env`.

Tests:
- [x] Backend unit test verifies the health endpoint.
- [x] Backend unit test verifies the example API endpoint.
- [x] Integration check verifies the example HTML loads at `/`.
- [x] Integration check verifies the example page can call the API.
- [x] Script smoke tests verify start and stop scripts exist and invoke the expected commands.

Success criteria:
- The app runs locally through Docker.
- Visiting `/` shows the example page.
- The example page displays data returned by the FastAPI API.

## Part 3: Add In Frontend

- [x] Configure the NextJS frontend for static export.
- [x] Build the existing frontend demo into static assets.
- [x] Update FastAPI to serve the static frontend at `/`.
- [x] Preserve the existing Kanban interactions: rename columns, add cards, delete cards, and drag cards.
- [x] Ensure Docker builds both backend and frontend output.

Tests:
- [x] Frontend unit tests pass.
- [x] Frontend e2e tests pass against the served app.
- [x] Backend/static integration test verifies `/` serves the built frontend.
- [x] Docker smoke test verifies the built container serves the Kanban board.

Success criteria:
- Running the local container shows the current Kanban board at `/`.
- The frontend is no longer only a standalone development demo.

## Part 4: Add A Fake User Sign In Experience

- [x] Add a login screen when an unauthenticated user visits `/`.
- [x] Accept only username `user` and password `password`.
- [x] Show the Kanban board after successful login.
- [x] Add logout behavior that returns to the login screen.
- [x] Keep auth simple and local to the MVP.

Tests:
- [x] Unit tests verify login form behavior and validation.
- [x] E2E test verifies unsuccessful login stays on the login screen.
- [x] E2E test verifies successful login opens the Kanban board.
- [x] E2E test verifies logout returns to login.

Success criteria:
- [x] A fresh visit to `/` requires login.
- [x] The hardcoded credentials unlock the board.
- [x] Logout works without refreshing the app manually.

## Part 5: Database Modeling

- [x] Propose the SQLite schema for users and Kanban board storage.
- [x] Store each user's board as JSON for the MVP.
- [x] Document the database path and creation behavior.
- [x] Document how the schema can support multiple users later.
- [x] Ask the user to review and approve the database approach before implementation.

Tests:
- [x] Documentation review verifies the schema supports the MVP user and future users.
- [x] Documentation review verifies board JSON shape is compatible with the frontend `BoardData`.

Success criteria:
- [x] The user approves the database schema.
- [x] The schema is simple enough for the MVP and clear enough to implement.

## Part 6: Backend

- [x] Add SQLite initialization that creates the database if it does not exist.
- [x] Add a default user compatible with the MVP login.
- [x] Add API routes to read the signed-in user's Kanban board.
- [x] Add API routes to update the signed-in user's Kanban board.
- [x] Validate board payloads at the API boundary.
- [x] Keep backend logic small and covered by tests.

Tests:
- [x] Backend unit tests verify database creation.
- [x] Backend unit tests verify default board creation.
- [x] Backend route tests verify reading a board.
- [x] Backend route tests verify updating a board.
- [x] Backend route tests verify invalid board payloads are rejected.

Success criteria:
- [x] The backend can create, read, and update the Kanban board for the MVP user.
- [x] Deleting the local database and restarting recreates a usable database.

## Part 7: Frontend + Backend

- [x] Replace in-memory board initialization with API-backed loading.
- [x] Persist column renames through the backend.
- [x] Persist card creation and deletion through the backend.
- [x] Persist drag-and-drop card movement through the backend.
- [x] Add loading and error states only where needed for a clear MVP experience.

Tests:
- [x] Frontend unit tests verify API-backed state transitions where practical.
- [x] Backend tests from Part 6 still pass.
- [x] E2E tests verify changes persist after page reload.
- [x] E2E tests verify rename, add, delete, and drag behavior against the backend.

Success criteria:
- [x] The Kanban board survives refreshes and server restarts.
- [x] The frontend behavior remains as close as possible to the existing demo.

## Part 8: AI Connectivity

- [x] Add OpenRouter client configuration using `OPENROUTER_API_KEY` from root `.env`.
- [x] Configure the model via `OPENROUTER_MODEL` (defaults to `openrouter/free`; validated with `openai/gpt-oss-20b:free`).
- [x] Add a backend route or internal service for a minimal AI connectivity check.
- [x] Test a simple `2+2` prompt.
- [x] Avoid logging secrets.

Tests:
- [x] Unit tests cover configuration failure when the key is missing.
- [x] Integration test or manual documented check verifies the `2+2` AI call works with a real key.
- [x] Mocked backend test verifies the AI client sends the expected model and prompt.

Success criteria:
- [x] The backend can make a successful OpenRouter request when a valid key is present.
- [x] Missing or invalid keys fail with a clear backend error.

## Part 9: AI Structured Kanban Updates

- [x] Send the current Kanban JSON, the user's message, and conversation history to the AI.
- [x] Require structured output with a user-facing reply and optional board update.
- [x] Validate AI responses before applying board changes.
- [x] Save AI-updated boards through the same persistence path used by manual changes.
- [x] Return both the assistant message and whether the board changed.

Tests:
- [x] Unit tests verify prompt construction includes board JSON and message history.
- [x] Unit tests verify valid structured board updates are accepted.
- [x] Unit tests verify invalid AI output is rejected safely.
- [x] Backend route tests verify board updates are persisted when returned by the AI.
- [x] Backend route tests verify normal chat replies do not alter the board.

Success criteria:
- [x] The AI can answer questions about the board.
- [x] Board mutations are only applied via validated `Board` payloads from structured AI output (with pragmatic fallbacks: embedded JSON in replies, and deterministic parsing for simple move phrases).

## Part 10: AI Chat Sidebar

- [x] Add a sidebar chat widget to the Kanban UI.
- [x] Show conversation history during the session.
- [x] Send user messages to the backend AI endpoint.
- [x] Refresh the board automatically when the AI returns a board update.
- [x] Keep the sidebar visually consistent with the existing color scheme and MVP scope.

Tests:
- [x] Frontend unit tests verify chat message rendering and submission.
- [x] Frontend unit tests verify board refresh after AI update.
- [x] E2E test verifies a mocked AI response appears in the sidebar.
- [x] E2E test verifies a mocked AI board update refreshes the Kanban.
- [x] Backend AI tests from Part 9 still pass.

E2E runs against `PLAYWRIGHT_BASE_URL` (see `frontend/playwright.config.ts`). That server must serve the **same** bundle as your workspace: after UI changes, run `npm run build` in `frontend/`, copy `frontend/out/` into `backend/app/static/frontend/`, then restart the API process or rebuild the Docker image before `npm run test:e2e`.

Success criteria:
- [x] The user can chat with the AI from the sidebar.
- [x] AI-driven board changes appear without manual refresh.
- [x] Manual Kanban workflows remain usable with the sidebar present.

**MVP plan scope:** Parts 1–10 are complete; there are no further phases in this document. Further work (deployment, real auth, multi-user, etc.) would be a new plan or backlog outside this MVP checklist.
