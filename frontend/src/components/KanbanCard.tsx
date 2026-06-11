import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import clsx from "clsx";
import { isDueDateOverdue, type Card, type Priority } from "@/lib/kanban";

type KanbanCardProps = {
  card: Card;
  onDelete: (cardId: string) => void;
  onEdit?: (cardId: string) => void;
};

const PRIORITY_STYLES: Record<Priority, string> = {
  low: "bg-[var(--primary-blue)]/10 text-[var(--primary-blue)]",
  medium: "bg-[var(--accent-yellow)]/15 text-[var(--accent-yellow)]",
  high: "bg-[var(--secondary-purple)]/10 text-[var(--secondary-purple)]",
  urgent: "bg-[var(--secondary-purple)] text-white",
};

export const KanbanCard = ({ card, onDelete, onEdit }: KanbanCardProps) => {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } =
    useSortable({ id: card.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  const overdue = isDueDateOverdue(card.due_date);

  return (
    <article
      ref={setNodeRef}
      style={style}
      className={clsx(
        "group relative rounded-xl border border-[var(--stroke)] bg-[var(--surface-strong)] px-3 py-3 shadow-[var(--shadow-card)]",
        "transition-all duration-150 hover:shadow-[var(--shadow-card-hover)] hover:border-[var(--primary-blue)]/30",
        isDragging && "opacity-60 shadow-[var(--shadow)] rotate-1"
      )}
      data-testid={`card-${card.id}`}
    >
      <div
        {...attributes}
        {...listeners}
        className="cursor-grab active:cursor-grabbing pr-7"
      >
        <h4 className="font-display text-sm font-semibold text-[var(--navy-dark)] leading-tight">
          {card.title}
        </h4>
        <p className="mt-1.5 text-xs leading-5 text-[var(--gray-text)] line-clamp-3">
          {card.details}
        </p>
        {(card.labels?.length ?? 0) > 0 ||
        card.priority ||
        card.due_date ||
        card.assignee ? (
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            {card.priority ? (
              <span
                data-testid={`priority-${card.id}`}
                className={clsx(
                  "rounded-md px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide",
                  PRIORITY_STYLES[card.priority]
                )}
              >
                {card.priority}
              </span>
            ) : null}
            {card.due_date ? (
              <span
                data-testid={`due-${card.id}`}
                className={clsx(
                  "rounded-md px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide",
                  overdue
                    ? "bg-[var(--secondary-purple)]/15 text-[var(--secondary-purple)]"
                    : "bg-[var(--surface)] text-[var(--navy-dark)]"
                )}
              >
                {overdue ? "Overdue " : "Due "}
                {card.due_date}
              </span>
            ) : null}
            {card.assignee ? (
              <span
                data-testid={`assignee-${card.id}`}
                className="rounded-md bg-[var(--primary-blue)]/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[var(--primary-blue)]"
              >
                {card.assignee}
              </span>
            ) : null}
            {(card.labels ?? []).map((label) => (
              <span
                key={label}
                className="rounded-md bg-[var(--surface)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--gray-text)]"
              >
                {label}
              </span>
            ))}
          </div>
        ) : null}
      </div>
      <div className="absolute top-2 right-2 flex items-center gap-0.5 opacity-0 transition group-hover:opacity-100 focus-within:opacity-100">
        {onEdit ? (
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              onEdit(card.id);
            }}
            onPointerDown={(event) => event.stopPropagation()}
            className="flex h-6 w-6 items-center justify-center rounded-md text-[var(--gray-text)] hover:bg-[var(--primary-blue)]/10 hover:text-[var(--primary-blue)] focus:outline-none focus:ring-2 focus:ring-[var(--primary-blue)]/40"
            aria-label={`Edit ${card.title}`}
            title={`Edit ${card.title}`}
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
              <path d="M12 20h9" />
              <path d="M16.5 3.5a2.121 2.121 0 1 1 3 3L7 19l-4 1 1-4L16.5 3.5z" />
            </svg>
          </button>
        ) : null}
        <button
          type="button"
          onClick={(event) => {
            event.stopPropagation();
            onDelete(card.id);
          }}
          onPointerDown={(event) => event.stopPropagation()}
          className="flex h-6 w-6 items-center justify-center rounded-md text-[var(--gray-text)] hover:bg-[var(--secondary-purple)]/10 hover:text-[var(--secondary-purple)] focus:outline-none focus:ring-2 focus:ring-[var(--primary-blue)]/40"
          aria-label={`Delete ${card.title}`}
          title={`Delete ${card.title}`}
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
            <path d="M3 6h18" />
            <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
            <path d="M19 6l-1.5 14a2 2 0 0 1-2 1.8h-7a2 2 0 0 1-2-1.8L5 6" />
            <path d="M10 11v6" />
            <path d="M14 11v6" />
          </svg>
        </button>
      </div>
    </article>
  );
};
