"use client";

import { useState, type FormEvent } from "react";
import clsx from "clsx";
import type { BoardSummary } from "@/lib/api";

type BoardSwitcherProps = {
  boards: BoardSummary[];
  currentBoardId: number | null;
  onSelect: (boardId: number) => void;
  onCreate: (title: string) => Promise<void> | void;
  onDelete?: (boardId: number) => Promise<void> | void;
};

export const BoardSwitcher = ({
  boards,
  currentBoardId,
  onSelect,
  onCreate,
  onDelete,
}: BoardSwitcherProps) => {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const current = boards.find((board) => board.id === currentBoardId) ?? null;

  const handleCreate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = title.trim();
    if (!trimmed) {
      return;
    }
    setBusy(true);
    setError("");
    try {
      await onCreate(trimmed);
      setTitle("");
      setOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create board.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="relative" data-testid="board-switcher">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="flex h-9 items-center gap-2 rounded-lg border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 text-xs font-semibold text-[var(--navy-dark)] transition hover:border-[var(--primary-blue)]"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent-yellow)]" />
        <span className="max-w-[180px] truncate uppercase tracking-wide">
          {current ? current.title : "Choose a board"}
        </span>
        <svg
          xmlns="http://www.w3.org/2000/svg"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          className="h-3.5 w-3.5 text-[var(--gray-text)]"
          aria-hidden="true"
        >
          <polyline points="6 9 12 15 18 9" />
        </svg>
      </button>

      {open ? (
        <div
          role="listbox"
          className="absolute left-0 z-40 mt-1.5 w-[280px] rounded-lg border border-[var(--stroke)] bg-[var(--surface-strong)] p-2 shadow-[var(--shadow)]"
        >
          <ul className="flex max-h-[260px] flex-col gap-0.5 overflow-y-auto">
            {boards.map((board) => {
              const isActive = board.id === currentBoardId;
              return (
                <li key={board.id} className="flex items-center gap-1">
                  <button
                    type="button"
                    role="option"
                    aria-selected={isActive}
                    onClick={() => {
                      onSelect(board.id);
                      setOpen(false);
                    }}
                    className={clsx(
                      "flex-1 rounded-md px-2.5 py-1.5 text-left text-xs font-semibold transition",
                      isActive
                        ? "bg-[var(--primary-blue)]/10 text-[var(--primary-blue)]"
                        : "text-[var(--navy-dark)] hover:bg-[var(--surface)]"
                    )}
                  >
                    <span className="block truncate">{board.title}</span>
                    <span className="block text-[10px] font-medium text-[var(--gray-text)]">
                      {board.column_count} cols · {board.card_count} cards
                    </span>
                  </button>
                  {onDelete && boards.length > 1 ? (
                    <button
                      type="button"
                      onClick={() => onDelete(board.id)}
                      aria-label={`Delete board ${board.title}`}
                      title="Delete board"
                      className="flex h-7 w-7 items-center justify-center rounded-md text-[var(--gray-text)] transition hover:bg-[var(--secondary-purple)]/10 hover:text-[var(--secondary-purple)]"
                    >
                      <svg
                        xmlns="http://www.w3.org/2000/svg"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        className="h-3.5 w-3.5"
                      >
                        <path d="M3 6h18" />
                        <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                        <path d="M19 6l-1.5 14a2 2 0 0 1-2 1.8h-7a2 2 0 0 1-2-1.8L5 6" />
                      </svg>
                    </button>
                  ) : null}
                </li>
              );
            })}
          </ul>

          <form
            onSubmit={handleCreate}
            className="mt-2 border-t border-[var(--stroke)] pt-2"
          >
            <label className="sr-only" htmlFor="new-board-title">
              New board title
            </label>
            <input
              id="new-board-title"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="New board title"
              className="w-full rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-2.5 py-1.5 text-xs font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
            />
            {error ? (
              <p className="mt-1 text-[11px] font-medium text-[var(--secondary-purple)]">
                {error}
              </p>
            ) : null}
            <button
              type="submit"
              disabled={busy || !title.trim()}
              className="mt-1.5 flex w-full items-center justify-center gap-1 rounded-md bg-[var(--primary-blue)] px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-white transition hover:brightness-110 disabled:opacity-50"
            >
              {busy ? "Creating…" : "Create board"}
            </button>
          </form>
        </div>
      ) : null}
    </div>
  );
};
