# Frontend Notes

This folder contains the current standalone NextJS Kanban demo for the Project Management MVP.

## Current Stack

- NextJS `16.1.6`
- React `19.2.3`
- TypeScript
- Tailwind CSS `4`
- `@dnd-kit` for drag and drop
- Vitest, Testing Library, and jsdom for unit tests
- Playwright for e2e tests

## Structure

- `src/app/page.tsx` renders the Kanban board.
- `src/app/layout.tsx` defines the app shell and fonts.
- `src/app/globals.css` defines Tailwind import, theme variables, and global styles.
- `src/components/KanbanBoard.tsx` owns the current in-memory board state and drag/drop handlers.
- `src/components/KanbanColumn.tsx` renders a column, editable title, cards, empty drop state, and new-card form.
- `src/components/KanbanCard.tsx` renders a sortable card and delete button.
- `src/components/KanbanCardPreview.tsx` renders the drag overlay preview.
- `src/components/NewCardForm.tsx` handles adding cards to a column.
- `src/lib/kanban.ts` contains board types, seed data, ID creation, and card movement logic.
- `src/**/*.test.tsx` and `src/**/*.test.ts` contain unit tests.
- `tests/kanban.spec.ts` contains Playwright e2e tests.

## Current Behavior

- The app renders one hardcoded Kanban board.
- The board has five columns.
- Column titles can be renamed inline.
- Cards can be added and removed.
- Cards can be reordered or moved between columns with drag and drop.
- All state is in memory. Refreshing the page resets the board.
- There is no sign in, backend API, database persistence, Docker integration, or AI chat yet.

## Commands

Run from this `frontend/` directory:

```bash
npm install
npm run dev
npm run build
npm run lint
npm run test:unit
npm run test:e2e
```

## Testing Notes

- `npm run test:unit` runs Vitest tests under `src/`.
- `npm run test:e2e` expects the integrated Docker app at `http://127.0.0.1:8000` and runs Playwright tests under `tests/`.
- Existing e2e coverage verifies board load, card creation, and drag movement.

## Implementation Guidance

- Keep changes simple and aligned with the root `AGENTS.md`.
- Preserve the MVP color variables from `src/app/globals.css` unless a later approved design change says otherwise.
- Use `src/lib/api.ts` for board API calls.
- Prefer updating the shared board types in `src/lib/kanban.ts` when board data changes.
- Do not add unrelated frontend features while integrating auth, persistence, or AI chat.
