"use client";

import { useEffect, useState, type FormEvent } from "react";
import { PRIORITY_OPTIONS, type Card, type Priority } from "@/lib/kanban";

type CardEditDialogProps = {
  card: Card;
  onSave: (next: Card) => void;
  onClose: () => void;
};

const splitLabels = (value: string): string[] => {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const raw of value.split(",")) {
    const trimmed = raw.trim();
    if (!trimmed || seen.has(trimmed)) {
      continue;
    }
    seen.add(trimmed);
    result.push(trimmed);
  }
  return result;
};

const joinLabels = (labels: string[] | undefined): string =>
  (labels ?? []).join(", ");

export const CardEditDialog = ({ card, onSave, onClose }: CardEditDialogProps) => {
  const [title, setTitle] = useState(card.title);
  const [details, setDetails] = useState(card.details);
  const [labels, setLabels] = useState(joinLabels(card.labels));
  const [priority, setPriority] = useState<Priority | "">(card.priority ?? "");
  const [dueDate, setDueDate] = useState(card.due_date ?? "");
  const [assignee, setAssignee] = useState(card.assignee ?? "");

  useEffect(() => {
    setTitle(card.title);
    setDetails(card.details);
    setLabels(joinLabels(card.labels));
    setPriority(card.priority ?? "");
    setDueDate(card.due_date ?? "");
    setAssignee(card.assignee ?? "");
  }, [card]);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!title.trim()) {
      return;
    }
    onSave({
      ...card,
      title: title.trim(),
      details: details.trim(),
      labels: splitLabels(labels),
      priority: priority === "" ? null : priority,
      due_date: dueDate.trim() ? dueDate : null,
      assignee: assignee.trim() ? assignee.trim() : null,
    });
  };

  return (
    <div
      role="dialog"
      aria-label="Edit card"
      data-testid="card-edit-dialog"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--navy-dark)]/40 px-4"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-[520px] rounded-xl border border-[var(--stroke)] bg-[var(--surface-strong)] p-6 shadow-[var(--shadow)]"
      >
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold text-[var(--navy-dark)]">
            Edit card
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-md p-1 text-[var(--gray-text)] hover:bg-[var(--surface)] hover:text-[var(--navy-dark)]"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              className="h-4 w-4"
            >
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        <div className="mt-5 space-y-4">
          <label className="block">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]">
              Title
            </span>
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              required
              className="mt-1.5 w-full rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 py-2 text-sm font-semibold text-[var(--navy-dark)] outline-none focus:border-[var(--primary-blue)]"
            />
          </label>

          <label className="block">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]">
              Details
            </span>
            <textarea
              value={details}
              onChange={(event) => setDetails(event.target.value)}
              rows={3}
              className="mt-1.5 w-full resize-none rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 py-2 text-sm text-[var(--navy-dark)] outline-none focus:border-[var(--primary-blue)]"
            />
          </label>

          <label className="block">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]">
              Labels (comma-separated)
            </span>
            <input
              value={labels}
              onChange={(event) => setLabels(event.target.value)}
              placeholder="urgent, backend"
              className="mt-1.5 w-full rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 py-2 text-sm text-[var(--navy-dark)] outline-none focus:border-[var(--primary-blue)]"
            />
          </label>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]">
                Priority
              </span>
              <select
                value={priority}
                onChange={(event) => setPriority(event.target.value as Priority | "")}
                className="mt-1.5 w-full rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 py-2 text-sm text-[var(--navy-dark)] outline-none focus:border-[var(--primary-blue)]"
              >
                <option value="">None</option>
                {PRIORITY_OPTIONS.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]">
                Due date
              </span>
              <input
                type="date"
                value={dueDate}
                onChange={(event) => setDueDate(event.target.value)}
                className="mt-1.5 w-full rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 py-2 text-sm text-[var(--navy-dark)] outline-none focus:border-[var(--primary-blue)]"
              />
            </label>

            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]">
                Assignee
              </span>
              <input
                value={assignee}
                onChange={(event) => setAssignee(event.target.value)}
                placeholder="alice"
                className="mt-1.5 w-full rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 py-2 text-sm text-[var(--navy-dark)] outline-none focus:border-[var(--primary-blue)]"
              />
            </label>
          </div>
        </div>

        <div className="mt-6 flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-[var(--stroke)] px-3 py-2 text-xs font-semibold text-[var(--navy-dark)] hover:border-[var(--navy-dark)]"
          >
            Cancel
          </button>
          <button
            type="submit"
            className="rounded-md bg-[var(--primary-blue)] px-4 py-2 text-xs font-semibold uppercase tracking-wide text-white hover:brightness-110"
          >
            Save changes
          </button>
        </div>
      </form>
    </div>
  );
};
