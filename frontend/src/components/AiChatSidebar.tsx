"use client";

import type { FormEvent, KeyboardEvent } from "react";
import { useEffect, useRef, useState } from "react";
import clsx from "clsx";
import { sendAiChat, type ChatTurn } from "@/lib/api";
import type { BoardData } from "@/lib/kanban";

type AiChatSidebarProps = {
  username: string;
  onBoardFromAi: (board: BoardData) => void;
};

export const AiChatSidebar = ({
  username,
  onBoardFromAi,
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
      const result = await sendAiChat(username, trimmed, messages);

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
      className={clsx(
        "flex w-full flex-col rounded-[24px] border border-[var(--stroke)] bg-white/90 shadow-[var(--shadow)] backdrop-blur",
        "lg:sticky lg:top-6 lg:max-h-[min(720px,calc(100vh-4rem))] lg:w-[min(100%,360px)] lg:shrink-0"
      )}
    >
      <div className="border-b border-[var(--stroke)] px-4 py-3">
        <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
          AI assistant
        </p>
        <p className="mt-1 text-sm font-semibold text-[var(--navy-dark)]">
          Ask about your board or request updates
        </p>
      </div>

      <div
        ref={listRef}
        data-testid="ai-chat-messages"
        className="flex min-h-[220px] flex-1 flex-col gap-3 overflow-y-auto px-4 py-3"
      >
        {messages.length === 0 ? (
          <p className="text-sm leading-6 text-[var(--gray-text)]">
            Messages stay in this session only. The board refreshes when the AI
            applies a change.
          </p>
        ) : null}
        {messages.map((turn, index) => (
          <div
            key={`${turn.role}-${index}`}
            className={clsx(
              "max-w-[95%] rounded-2xl px-3 py-2 text-sm leading-6",
              turn.role === "user"
                ? "ml-auto bg-[var(--primary-blue)]/15 text-[var(--navy-dark)]"
                : "mr-auto border border-[var(--stroke)] bg-[var(--surface)] text-[var(--navy-dark)]"
            )}
          >
            {turn.content}
          </div>
        ))}
        {busy ? (
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
            Thinking
          </p>
        ) : null}
      </div>

      <form
        onSubmit={handleSubmit}
        className="border-t border-[var(--stroke)] px-4 py-3"
      >
        <label className="sr-only" htmlFor="ai-chat-input">
          Chat message
        </label>
        <textarea
          id="ai-chat-input"
          data-testid="ai-chat-input"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleKeyDown}
          rows={3}
          disabled={busy}
          placeholder="Ask or describe a change. Enter to send, Shift+Enter for a new line."
          className="w-full resize-none rounded-2xl border border-[var(--stroke)] bg-white px-3 py-2 text-sm text-[var(--navy-dark)] outline-none ring-[var(--primary-blue)] focus:ring-2 disabled:opacity-60"
        />
        {chatError ? (
          <p className="mt-2 text-xs font-medium text-[var(--secondary-purple)]">
            {chatError}
          </p>
        ) : null}
        <button
          type="submit"
          disabled={busy || !draft.trim()}
          className="mt-3 w-full rounded-full bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-wide text-white transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </aside>
  );
};
