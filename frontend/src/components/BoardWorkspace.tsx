"use client";

import { useCallback, useEffect, useState } from "react";
import { BoardSwitcher } from "@/components/BoardSwitcher";
import { KanbanBoard } from "@/components/KanbanBoard";
import {
  type BoardSummary,
  type CurrentUser,
  createBoardForUser,
  deleteBoardById,
  listBoards,
} from "@/lib/api";

const CURRENT_BOARD_KEY = "pm-current-board-id";

const persistCurrentBoardId = (id: number | null) => {
  if (typeof window === "undefined") {
    return;
  }
  try {
    if (id === null) {
      localStorage.removeItem(CURRENT_BOARD_KEY);
    } else {
      localStorage.setItem(CURRENT_BOARD_KEY, String(id));
    }
  } catch {
    /* ignore */
  }
};

const readPersistedBoardId = (): number | null => {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    const raw = localStorage.getItem(CURRENT_BOARD_KEY);
    if (!raw) {
      return null;
    }
    const parsed = Number.parseInt(raw, 10);
    return Number.isFinite(parsed) ? parsed : null;
  } catch {
    return null;
  }
};

type BoardWorkspaceProps = {
  user: CurrentUser;
  onLogout: () => void;
};

export const BoardWorkspace = ({ user, onLogout }: BoardWorkspaceProps) => {
  const [boards, setBoards] = useState<BoardSummary[]>([]);
  const [currentBoardId, setCurrentBoardId] = useState<number | null>(null);
  const [loadError, setLoadError] = useState("");
  const [loading, setLoading] = useState(true);

  const refreshBoards = useCallback(async (): Promise<BoardSummary[]> => {
    const next = await listBoards();
    setBoards(next);
    return next;
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError("");
    listBoards()
      .then((fetched) => {
        if (!active) {
          return;
        }
        setBoards(fetched);
        if (fetched.length === 0) {
          setCurrentBoardId(null);
          return;
        }
        const persisted = readPersistedBoardId();
        const chosen =
          persisted && fetched.some((board) => board.id === persisted)
            ? persisted
            : fetched[0].id;
        setCurrentBoardId(chosen);
        persistCurrentBoardId(chosen);
      })
      .catch((error) => {
        if (!active) {
          return;
        }
        setLoadError(
          error instanceof Error ? error.message : "Unable to load boards."
        );
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [user.id]);

  const handleSelectBoard = (boardId: number) => {
    setCurrentBoardId(boardId);
    persistCurrentBoardId(boardId);
  };

  const handleCreateBoard = async (title: string) => {
    const created = await createBoardForUser(title);
    const next = await refreshBoards();
    const selected = next.find((board) => board.id === created.id);
    if (selected) {
      setCurrentBoardId(selected.id);
      persistCurrentBoardId(selected.id);
    }
  };

  const handleDeleteBoard = async (boardId: number) => {
    if (typeof window !== "undefined" && !window.confirm("Delete this board?")) {
      return;
    }
    await deleteBoardById(boardId);
    const next = await refreshBoards();
    if (boardId === currentBoardId) {
      const fallback = next[0]?.id ?? null;
      setCurrentBoardId(fallback);
      persistCurrentBoardId(fallback);
    }
  };

  const handleBoardMetaChange = useCallback((title: string, id: number) => {
    setBoards((prev) =>
      prev.map((board) => (board.id === id ? { ...board, title } : board))
    );
  }, []);

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[var(--surface)] px-6 py-12">
        <p className="text-sm font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
          Loading workspace…
        </p>
      </main>
    );
  }

  if (loadError) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[var(--surface)] px-6 py-12">
        <section className="w-full max-w-[420px] rounded-[8px] border border-[var(--stroke)] bg-[var(--surface-strong)] p-8 shadow-[var(--shadow)]">
          <h1 className="font-display text-2xl font-semibold text-[var(--navy-dark)]">
            Workspace unavailable
          </h1>
          <p className="mt-3 text-sm leading-6 text-[var(--gray-text)]">
            {loadError}
          </p>
          <button
            type="button"
            onClick={onLogout}
            className="mt-4 rounded-md border border-[var(--stroke)] px-3 py-2 text-xs font-semibold text-[var(--navy-dark)] hover:border-[var(--primary-blue)]"
          >
            Sign out
          </button>
        </section>
      </main>
    );
  }

  if (!currentBoardId) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[var(--surface)] px-6 py-12">
        <section className="w-full max-w-[420px] rounded-[8px] border border-[var(--stroke)] bg-[var(--surface-strong)] p-8 shadow-[var(--shadow)]">
          <h1 className="font-display text-2xl font-semibold text-[var(--navy-dark)]">
            Welcome, {user.display_name}
          </h1>
          <p className="mt-2 text-sm text-[var(--gray-text)]">
            You have no boards yet. Create one to get started.
          </p>
          <button
            type="button"
            onClick={() =>
              handleCreateBoard("My Board").catch((error) =>
                setLoadError(error instanceof Error ? error.message : "Failed.")
              )
            }
            className="mt-4 w-full rounded-md bg-[var(--primary-blue)] px-3 py-2 text-xs font-semibold uppercase tracking-wide text-white hover:brightness-110"
          >
            Create my first board
          </button>
        </section>
      </main>
    );
  }

  return (
    <KanbanBoard
      boardId={currentBoardId}
      user={user}
      boards={boards}
      onSelectBoard={handleSelectBoard}
      onCreateBoard={handleCreateBoard}
      onDeleteBoard={boards.length > 1 ? handleDeleteBoard : undefined}
      onBoardMetaChange={handleBoardMetaChange}
      onLogout={onLogout}
      switcher={
        <BoardSwitcher
          boards={boards}
          currentBoardId={currentBoardId}
          onSelect={handleSelectBoard}
          onCreate={handleCreateBoard}
          onDelete={boards.length > 1 ? handleDeleteBoard : undefined}
        />
      }
    />
  );
};
