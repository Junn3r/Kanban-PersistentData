"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
  closestCorners,
  pointerWithin,
  rectIntersection,
  type CollisionDetection,
  type DragEndEvent,
  type DragOverEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { AiChatSidebar } from "@/components/AiChatSidebar";
import { CardEditDialog } from "@/components/CardEditDialog";
import { KanbanColumn } from "@/components/KanbanColumn";
import { KanbanCardPreview } from "@/components/KanbanCardPreview";
import { ThemeToggle } from "@/components/ThemeToggle";
import {
  readBoard,
  readBoardEnvelope,
  updateBoard,
  updateBoardEnvelope,
  type BoardSummary,
  type CurrentUser,
} from "@/lib/api";
import { createId, moveCard, type BoardData, type Card } from "@/lib/kanban";

type KanbanBoardProps = {
  // Legacy: username-based fetch (kept for older tests / demos).
  username?: string;
  onLogout?: () => void;

  // New: multi-board mode.
  boardId?: number;
  user?: CurrentUser;
  boards?: BoardSummary[];
  switcher?: ReactNode;
  onSelectBoard?: (boardId: number) => void;
  onCreateBoard?: (title: string) => Promise<void> | void;
  onDeleteBoard?: (boardId: number) => Promise<void> | void;
  onBoardMetaChange?: (title: string, boardId: number) => void;
};

export const KanbanBoard = ({
  username = "user",
  onLogout,
  boardId,
  user,
  boards,
  switcher,
  onBoardMetaChange,
}: KanbanBoardProps) => {
  const [board, setBoard] = useState<BoardData | null>(null);
  const [boardTitle, setBoardTitle] = useState<string | null>(null);
  const [activeCardId, setActiveCardId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [lastOverId, setLastOverId] = useState<string | null>(null);
  const [debugEnabled, setDebugEnabled] = useState(false);
  const [chatOpen, setChatOpen] = useState(true);
  const [editingCardId, setEditingCardId] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    const params = new URLSearchParams(window.location.search);
    setDebugEnabled(params.get("dndDebug") === "1");
  }, []);

  const collisionDetection: CollisionDetection = (args) => {
    const columnIds = new Set(board?.columns.map((c) => c.id) ?? []);
    const preferColumns = (collisions: ReturnType<typeof closestCenter>) => {
      const columnCollision = collisions.find((collision) =>
        columnIds.has(String(collision.id))
      );
      return columnCollision ? [columnCollision] : collisions;
    };

    const pointer = pointerWithin(args);
    if (pointer.length > 0) {
      return preferColumns(pointer);
    }

    const intersections = rectIntersection(args);
    if (intersections.length > 0) {
      return preferColumns(intersections);
    }

    return preferColumns(closestCorners(args));
  };

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 6 },
    })
  );

  useEffect(() => {
    let active = true;
    const loadBoard = async () => {
      try {
        setError("");
        if (boardId !== undefined) {
          const envelope = await readBoardEnvelope(boardId);
          if (!active) return;
          setBoard(envelope.board);
          setBoardTitle(envelope.title);
        } else {
          const data = await readBoard(username);
          if (!active) return;
          setBoard(data);
          setBoardTitle(null);
        }
      } catch {
        if (active) {
          setError("Unable to load the board.");
        }
      }
    };

    void loadBoard();
    return () => {
      active = false;
    };
  }, [boardId, username]);

  const cardsById = useMemo(() => board?.cards ?? {}, [board?.cards]);

  const totalCards = useMemo(
    () => (board ? Object.keys(board.cards).length : 0),
    [board]
  );

  const persistBoard = (nextBoard: BoardData) => {
    if (boardId !== undefined) {
      void updateBoardEnvelope(boardId, { board: nextBoard }).catch(() => {
        setError("Unable to save the board.");
      });
    } else {
      void updateBoard(username, nextBoard).catch(() => {
        setError("Unable to save the board.");
      });
    }
  };

  const renameDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const titleDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const applyBoardUpdate = (update: (board: BoardData) => BoardData) => {
    setBoard((prev) => {
      if (!prev) {
        return prev;
      }

      const nextBoard = update(prev);
      persistBoard(nextBoard);
      return nextBoard;
    });
  };

  const handleDragStart = (event: DragStartEvent) => {
    setActiveCardId(event.active.id as string);
    setLastOverId(null);
  };

  const handleDragOver = (event: DragOverEvent) => {
    setLastOverId(event.over?.id ? String(event.over.id) : null);
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    setActiveCardId(null);
    setLastOverId(over?.id ? String(over.id) : null);

    if (!over || active.id === over.id) {
      return;
    }

    applyBoardUpdate((prev) => ({
      ...prev,
      columns: moveCard(prev.columns, active.id as string, over.id as string),
    }));
  };

  const handleRenameColumn = (columnId: string, title: string) => {
    setBoard((prev) => {
      if (!prev) return prev;
      const nextBoard = {
        ...prev,
        columns: prev.columns.map((column) =>
          column.id === columnId ? { ...column, title } : column
        ),
      };
      if (renameDebounceRef.current) clearTimeout(renameDebounceRef.current);
      renameDebounceRef.current = setTimeout(() => persistBoard(nextBoard), 500);
      return nextBoard;
    });
  };

  const handleAddCard = (columnId: string, title: string, details: string) => {
    const id = createId("card");
    applyBoardUpdate((prev) => ({
      ...prev,
      cards: {
        ...prev.cards,
        [id]: {
          id,
          title,
          details: details || "No details yet.",
          labels: [],
          priority: null,
          due_date: null,
          assignee: null,
        },
      },
      columns: prev.columns.map((column) =>
        column.id === columnId
          ? { ...column, cardIds: [...column.cardIds, id] }
          : column
      ),
    }));
  };

  const handleDeleteCard = (_columnId: string, cardId: string) => {
    applyBoardUpdate((prev) => ({
      ...prev,
      cards: Object.fromEntries(
        Object.entries(prev.cards).filter(([id]) => id !== cardId)
      ),
      columns: prev.columns.map((column) => ({
        ...column,
        cardIds: column.cardIds.filter((id) => id !== cardId),
      })),
    }));
  };

  const handleEditCardSave = (next: Card) => {
    applyBoardUpdate((prev) => ({
      ...prev,
      cards: { ...prev.cards, [next.id]: next },
    }));
    setEditingCardId(null);
  };

  const handleRenameBoardTitle = (nextTitle: string) => {
    setBoardTitle(nextTitle);
    if (boardId === undefined) {
      return;
    }
    if (titleDebounceRef.current) {
      clearTimeout(titleDebounceRef.current);
    }
    titleDebounceRef.current = setTimeout(() => {
      void updateBoardEnvelope(boardId, { title: nextTitle.trim() || "Untitled" })
        .then((envelope) => {
          onBoardMetaChange?.(envelope.title, envelope.id);
        })
        .catch(() => {
          setError("Unable to rename the board.");
        });
    }, 500);
  };

  const activeCard = activeCardId ? cardsById[activeCardId] : null;
  const editingCard = editingCardId ? cardsById[editingCardId] : null;

  if (error && !board) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[var(--surface)] px-6 py-12">
        <section className="w-full max-w-[420px] rounded-[8px] border border-[var(--stroke)] bg-[var(--surface-strong)] p-8 shadow-[var(--shadow)]">
          <h1 className="font-display text-3xl font-semibold text-[var(--navy-dark)]">
            Board unavailable
          </h1>
          <p className="mt-3 text-sm leading-6 text-[var(--gray-text)]">
            {error}
          </p>
        </section>
      </main>
    );
  }

  if (!board) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[var(--surface)] px-6 py-12">
        <p className="text-sm font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
          Loading board
        </p>
      </main>
    );
  }

  const aiTarget = boardId !== undefined ? { boardId, username: undefined } : { boardId: undefined, username };

  return (
    <div className="flex min-h-screen flex-col bg-[var(--surface)]">
      <header className="sticky top-0 z-30 border-b border-[var(--stroke)] bg-[var(--surface-strong)]/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1920px] items-center justify-between gap-4 px-5 py-2.5">
          <div className="flex items-center gap-3 min-w-0">
            <div
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-[var(--primary-blue)] to-[var(--secondary-purple)] text-white shadow-sm"
              aria-hidden="true"
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-5 w-5"
              >
                <rect x="3" y="3" width="7" height="18" rx="1.5" />
                <rect x="14" y="3" width="7" height="11" rx="1.5" />
              </svg>
            </div>
            <div className="min-w-0">
              {boardId !== undefined && boardTitle !== null ? (
                <input
                  value={boardTitle}
                  onChange={(event) => handleRenameBoardTitle(event.target.value)}
                  aria-label="Board title"
                  className="bg-transparent font-display text-lg font-semibold text-[var(--navy-dark)] leading-tight outline-none focus:text-[var(--primary-blue)] w-full max-w-[260px] truncate"
                />
              ) : (
                <h1 className="font-display text-lg font-semibold text-[var(--navy-dark)] leading-tight truncate">
                  Kanban Studio
                </h1>
              )}
              <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[var(--gray-text)] leading-tight">
                {board.columns.length} columns · {totalCards} cards
                {user ? ` · ${user.display_name}` : ""}
                {boards && boards.length > 1 ? ` · ${boards.length} boards` : ""}
              </p>
            </div>
          </div>

          <div className="hidden md:flex items-center gap-3">
            {switcher}
            <nav className="hidden lg:flex items-center gap-1.5 overflow-x-auto">
              {board.columns.map((column) => {
                const count = column.cardIds.length;
                return (
                  <div
                    key={column.id}
                    className="flex items-center gap-1.5 rounded-md border border-[var(--stroke)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-semibold text-[var(--navy-dark)] whitespace-nowrap"
                    title={column.title}
                  >
                    <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent-yellow)]" />
                    <span className="max-w-[120px] truncate uppercase tracking-wide">
                      {column.title}
                    </span>
                    <span className="text-[10px] text-[var(--gray-text)]">
                      {count}
                    </span>
                  </div>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <ThemeToggle />
            <button
              type="button"
              onClick={() => setChatOpen((v) => !v)}
              className="flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--stroke)] bg-[var(--surface-strong)] text-[var(--navy-dark)] transition hover:border-[var(--primary-blue)] hover:text-[var(--primary-blue)]"
              aria-label={chatOpen ? "Hide AI assistant" : "Show AI assistant"}
              title={chatOpen ? "Hide AI assistant" : "Show AI assistant"}
              aria-pressed={chatOpen}
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-4 w-4"
                aria-hidden="true"
              >
                <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
              </svg>
            </button>
            {onLogout ? (
              <button
                type="button"
                onClick={onLogout}
                className="flex h-9 items-center gap-1.5 rounded-lg border border-[var(--stroke)] bg-[var(--surface-strong)] px-2.5 text-xs font-semibold text-[var(--navy-dark)] transition hover:border-[var(--secondary-purple)] hover:text-[var(--secondary-purple)]"
                aria-label="Log out"
                title="Log out"
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-4 w-4"
                  aria-hidden="true"
                >
                  <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                  <polyline points="16 17 21 12 16 7" />
                  <line x1="21" y1="12" x2="9" y2="12" />
                </svg>
                <span className="hidden sm:inline">Log out</span>
              </button>
            ) : null}
          </div>
        </div>
        {error ? (
          <div className="border-t border-[var(--secondary-purple)]/30 bg-[var(--secondary-purple)]/5 px-5 py-1.5">
            <p className="text-xs font-medium text-[var(--secondary-purple)]">
              {error}
            </p>
          </div>
        ) : null}
      </header>

      <div className="flex flex-1 min-h-0 overflow-hidden">
        <DndContext
          sensors={sensors}
          collisionDetection={collisionDetection}
          onDragStart={handleDragStart}
          onDragOver={handleDragOver}
          onDragEnd={handleDragEnd}
        >
          {debugEnabled ? (
            <div className="fixed bottom-4 left-4 z-50 rounded-xl border border-[var(--stroke)] bg-[var(--surface-strong)]/90 px-4 py-3 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)] shadow-[var(--shadow)] backdrop-blur">
              <div>active: {activeCardId ?? "—"}</div>
              <div>over: {lastOverId ?? "—"}</div>
            </div>
          ) : null}

          <section className="flex-1 min-w-0 overflow-x-auto overflow-y-hidden">
            <div className="flex h-full gap-3 px-4 py-4 min-w-max xl:min-w-0 xl:grid xl:grid-cols-5 xl:gap-3">
              {board.columns.map((column) => (
                <KanbanColumn
                  key={column.id}
                  column={column}
                  cards={column.cardIds.map((cardId) => board.cards[cardId])}
                  onRename={handleRenameColumn}
                  onAddCard={handleAddCard}
                  onDeleteCard={handleDeleteCard}
                  onEditCard={(id) => setEditingCardId(id)}
                />
              ))}
            </div>
          </section>

          <DragOverlay>
            {activeCard ? (
              <div className="w-[280px]">
                <KanbanCardPreview card={activeCard} />
              </div>
            ) : null}
          </DragOverlay>
        </DndContext>

        {chatOpen ? (
          <AiChatSidebar
            target={aiTarget}
            onBoardFromAi={(next) => setBoard(next)}
            onClose={() => setChatOpen(false)}
          />
        ) : null}
      </div>

      {editingCard ? (
        <CardEditDialog
          card={editingCard}
          onSave={handleEditCardSave}
          onClose={() => setEditingCardId(null)}
        />
      ) : null}
    </div>
  );
};
