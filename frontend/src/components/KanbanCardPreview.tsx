import type { Card } from "@/lib/kanban";

type KanbanCardPreviewProps = {
  card: Card;
};

export const KanbanCardPreview = ({ card }: KanbanCardPreviewProps) => (
  <article className="rotate-1 rounded-xl border border-[var(--primary-blue)]/30 bg-[var(--surface-strong)] px-3 py-3 shadow-[var(--shadow)]">
    <h4 className="font-display text-sm font-semibold text-[var(--navy-dark)] leading-tight">
      {card.title}
    </h4>
    <p className="mt-1.5 text-xs leading-5 text-[var(--gray-text)] line-clamp-3">
      {card.details}
    </p>
  </article>
);
