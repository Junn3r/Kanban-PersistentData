"use client";

import type { FormEvent, KeyboardEvent } from "react";
import { useEffect, useRef, useState } from "react";
import clsx from "clsx";
import { sendAiChat, sendAiChatToBoard, type ChatTurn } from "@/lib/api";
import type { BoardData } from "@/lib/kanban";

type AiChatTarget =
  | { boardId: number; username?: undefined }
  | { boardId?: undefined; username: string };

type AiChatSidebarProps = {
  target: AiChatTarget;
  onBoardFromAi: (board: BoardData) => void;
  onClose?: () => void;
};

export const AiChatSidebar = ({
  target,
  onBoardFromAi,
  onClose,
}: AiChatSidebarProps) => {
  const [messages, setMessages] = useState<ChatTurn[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [chatError, setChatError] = useState("");
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const node = listRef.current;
    if (!node) {
      return;
    }
    node.scrollTop = node.scrollHeight;
  }, [messages, busy]);

  const submitChat = async () => {
    const trimmed = draft.trim();
    if (!trimmed || busy) {
      return;
    }

    const userTurn: ChatTurn = { role: "user", content: trimmed };
    const nextHistory = [...messages, userTurn];

    setDraft("");
    setMessages(nextHistory);
    setBusy(true);
    setChatError("");

    try {
      const result =
        target.boardId !== undefined
          ? await sendAiChatToBoard(target.boardId, trimmed, messages)
          : await sendAiChat(target.username, trimmed, messages);

      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: result.reply },
      ]);

      if (result.board_changed) {
        onBoardFromAi(result.board);
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Unable to reach AI.";
      setChatError(message);
      setMessages((prev) => prev.slice(0, -1));
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    await submitChat();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== "Enter" || event.shiftKey) {
      return;
    }
    event.preventDefault();
    void submitChat();
  };

  return (
    <aside
      data-testid="ai-chat-sidebar"
      className="flex w-[340px] shrink-0 flex-col border-l border-[var(--stroke)] bg-[var(--surface-strong)]"
    >
      <div className="flex items-center justify-between gap-2 border-b border-[var(--stroke)] px-3.5 py-2.5">
        <div className="flex items-center gap-2 min-w-0">
          <div
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[var(--secondary-purple)]/10 text-[var(--secondary-purple)]"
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
              className="h-4 w-4"
            >
              <path d="M12 2a3 3 0 0 0-3 3v1H7a4 4 0 0 0-4 4v6a4 4 0 0 0 4 4h10a4 4 0 0 0 4-4v-6a4 4 0 0 0-4-4h-2V5a3 3 0 0 0-3-3z" />
              <circle cx="9" cy="13" r="1" fill="currentColor" />
              <circle cx="15" cy="13" r="1" fill="currentColor" />
            </svg>
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-[var(--navy-dark)] leading-tight truncate">
              AI assistant
            </p>
            <p className="text-[10px] font-medium uppercase tracking-[0.15em] text-[var(--gray-text)] leading-tight">
              Ask or request changes
            </p>
          </div>
        </div>
        {onClose ? (
          <button
            type="button"
            onClick={onClose}
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-[var(--gray-text)] transition hover:bg-[var(--surface)] hover:text-[var(--navy-dark)]"
            aria-label="Close AI assistant"
            title="Close"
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
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        ) : null}
      </div>

      <div
        ref={listRef}
        data-testid="ai-chat-messages"
        className="flex flex-1 flex-col gap-2.5 overflow-y-auto px-3.5 py-3 min-h-0"
      >
        {messages.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[var(--stroke)] bg-[var(--surface)] px-3 py-3">
            <p className="text-xs leading-5 text-[var(--gray-text)]">
              Messages stay in this session only. The board refreshes when the AI
              applies a change.
            </p>
          </div>
        ) : null}
        {messages.map((turn, index) => (
          <div
            key={`${turn.role}-${index}`}
            className={clsx(
              "max-w-[90%] rounded-xl px-3 py-2 text-sm leading-5",
              turn.role === "user"
                ? "ml-auto bg-[var(--primary-blue)] text-white"
                : "mr-auto border border-[var(--stroke)] bg-[var(--surface)] text-[var(--navy-dark)]"
            )}
          >
            {turn.content}
          </div>
        ))}
        {busy ? (
          <div className="mr-auto flex items-center gap-1.5 rounded-xl border border-[var(--stroke)] bg-[var(--surface)] px-3 py-2">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--primary-blue)]" />
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--primary-blue)] [animation-delay:150ms]" />
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--primary-blue)] [animation-delay:300ms]" />
          </div>
        ) : null}
      </div>

      <form
        onSubmit={handleSubmit}
        className="border-t border-[var(--stroke)] px-3 py-2.5"
      >
        <label className="sr-only" htmlFor="ai-chat-input">
          Chat message
        </label>
        <div className="relative">
          <textarea
            id="ai-chat-input"
            data-testid="ai-chat-input"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleKeyDown}
            rows={2}
            disabled={busy}
            placeholder="Ask or describe a change…"
            className="w-full resize-none rounded-lg border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 py-2 pr-10 text-sm text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)] focus:ring-2 focus:ring-[var(--primary-blue)]/20 disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={busy || !draft.trim()}
            aria-label="Send"
            title="Send (Enter)"
            className="absolute bottom-2 right-2 flex h-7 w-7 items-center justify-center rounded-md bg-[var(--secondary-purple)] text-white transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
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
              aria-hidden="true"
            >
              <line x1="22" y1="2" x2="11" y2="13" />
              <polygon points="22 2 15 22 11 13 2 9 22 2" />
            </svg>
            <span className="sr-only">Send</span>
          </button>
        </div>
        {chatError ? (
          <p className="mt-2 text-xs font-medium text-[var(--secondary-purple)]">
            {chatError}
          </p>
        ) : (
          <p className="mt-1.5 text-[10px] text-[var(--gray-text)]">
            Enter to send · Shift+Enter for newline
          </p>
        )}
      </form>
    </aside>
  );
};
