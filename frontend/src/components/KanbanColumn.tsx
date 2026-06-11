import clsx from "clsx";
import { useDroppable } from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import type { Card, Column } from "@/lib/kanban";
import { KanbanCard } from "@/components/KanbanCard";
import { NewCardForm } from "@/components/NewCardForm";

type KanbanColumnProps = {
  column: Column;
  cards: Card[];
  onRename: (columnId: string, title: string) => void;
  onAddCard: (columnId: string, title: string, details: string) => void;
  onDeleteCard: (columnId: string, cardId: string) => void;
  onEditCard?: (cardId: string) => void;
};

export const KanbanColumn = ({
  column,
  cards,
  onRename,
  onAddCard,
  onDeleteCard,
  onEditCard,
}: KanbanColumnProps) => {
  const { setNodeRef, isOver } = useDroppable({ id: column.id });

  return (
    <section
      className={clsx(
        "relative flex w-[280px] xl:w-auto flex-col rounded-xl border border-[var(--stroke)] bg-[var(--surface-strong)] shadow-sm transition",
        isOver && "ring-2 ring-[var(--accent-yellow)] border-[var(--accent-yellow)]"
      )}
      data-testid={`column-${column.id}`}
    >
      <header className="flex items-center gap-2 border-b border-[var(--stroke)] px-3 py-2.5">
        <span
          className="h-2 w-2 shrink-0 rounded-full bg-[var(--accent-yellow)]"
          aria-hidden="true"
        />
        <input
          value={column.title}
          onChange={(event) => onRename(column.id, event.target.value)}
          className="min-w-0 flex-1 bg-transparent font-display text-sm font-semibold text-[var(--navy-dark)] outline-none focus:text-[var(--primary-blue)]"
          aria-label="Column title"
        />
        <span
          className="shrink-0 rounded-md bg-[var(--surface)] px-2 py-0.5 text-[11px] font-semibold text-[var(--gray-text)]"
          aria-label={`${cards.length} cards`}
        >
          {cards.length}
        </span>
      </header>

      <div ref={setNodeRef} className="relative flex flex-1 flex-col min-h-0">
        <div className="flex flex-1 flex-col gap-2 overflow-y-auto px-2.5 py-2.5 min-h-[120px]">
          <SortableContext items={column.cardIds} strategy={verticalListSortingStrategy}>
            {cards.map((card) => (
              <KanbanCard
                key={card.id}
                card={card}
                onDelete={(cardId) => onDeleteCard(column.id, cardId)}
                onEdit={onEditCard}
              />
            ))}
          </SortableContext>
          {cards.length === 0 && (
            <div className="flex flex-1 items-center justify-center rounded-lg border border-dashed border-[var(--stroke)] px-3 py-8 text-center text-[11px] font-semibold uppercase tracking-[0.15em] text-[var(--gray-text)]">
              Drop a card here
            </div>
          )}
        </div>
        <div className="border-t border-[var(--stroke)] px-2.5 py-2">
          <NewCardForm
            onAdd={(title, details) => onAddCard(column.id, title, details)}
          />
        </div>
      </div>
    </section>
  );
};
