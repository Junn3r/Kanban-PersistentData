import { useState, type FormEvent } from "react";

const initialFormState = { title: "", details: "" };

type NewCardFormProps = {
  onAdd: (title: string, details: string) => void;
};

export const NewCardForm = ({ onAdd }: NewCardFormProps) => {
  const [isOpen, setIsOpen] = useState(false);
  const [formState, setFormState] = useState(initialFormState);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!formState.title.trim()) {
      return;
    }
    onAdd(formState.title.trim(), formState.details.trim());
    setFormState(initialFormState);
    setIsOpen(false);
  };

  if (isOpen) {
    return (
      <form onSubmit={handleSubmit} className="space-y-2">
        <input
          value={formState.title}
          onChange={(event) =>
            setFormState((prev) => ({ ...prev, title: event.target.value }))
          }
          placeholder="Card title"
          className="w-full rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-2.5 py-1.5 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)] focus:ring-2 focus:ring-[var(--primary-blue)]/20"
          required
          autoFocus
        />
        <textarea
          value={formState.details}
          onChange={(event) =>
            setFormState((prev) => ({ ...prev, details: event.target.value }))
          }
          placeholder="Details"
          rows={2}
          className="w-full resize-none rounded-md border border-[var(--stroke)] bg-[var(--surface-strong)] px-2.5 py-1.5 text-xs text-[var(--gray-text)] outline-none transition focus:border-[var(--primary-blue)] focus:ring-2 focus:ring-[var(--primary-blue)]/20"
        />
        <div className="flex items-center gap-1.5">
          <button
            type="submit"
            className="flex-1 rounded-md bg-[var(--primary-blue)] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-white transition hover:brightness-110"
          >
            Add card
          </button>
          <button
            type="button"
            onClick={() => {
              setIsOpen(false);
              setFormState(initialFormState);
            }}
            className="flex h-7 w-7 items-center justify-center rounded-md border border-[var(--stroke)] text-[var(--gray-text)] transition hover:text-[var(--navy-dark)] hover:border-[var(--navy-dark)]"
            aria-label="Cancel"
            title="Cancel"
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
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>
      </form>
    );
  }

  return (
    <button
      type="button"
      onClick={() => setIsOpen(true)}
      className="flex w-full items-center justify-center gap-1.5 rounded-md border border-dashed border-[var(--stroke)] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-[var(--gray-text)] transition hover:border-[var(--primary-blue)] hover:text-[var(--primary-blue)] hover:bg-[var(--primary-blue)]/5"
    >
      <svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-3.5 w-3.5"
        aria-hidden="true"
      >
        <line x1="12" y1="5" x2="12" y2="19" />
        <line x1="5" y1="12" x2="19" y2="12" />
      </svg>
      Add a card
    </button>
  );
};
