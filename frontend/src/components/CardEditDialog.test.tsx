import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { CardEditDialog } from "@/components/CardEditDialog";
import type { Card } from "@/lib/kanban";

const baseCard: Card = {
  id: "card-1",
  title: "Plan release",
  details: "Pin scope and call it",
  labels: ["release", "urgent"],
  priority: "high",
  due_date: "2026-12-31",
  assignee: "alice",
};

describe("CardEditDialog", () => {
  it("renders the existing card values", () => {
    render(<CardEditDialog card={baseCard} onSave={vi.fn()} onClose={vi.fn()} />);

    expect(screen.getByDisplayValue("Plan release")).toBeInTheDocument();
    expect(screen.getByDisplayValue("release, urgent")).toBeInTheDocument();
    expect(screen.getByDisplayValue("alice")).toBeInTheDocument();
    expect(screen.getByDisplayValue("2026-12-31")).toBeInTheDocument();
  });

  it("emits a clean update payload on save", async () => {
    const onSave = vi.fn();
    const onClose = vi.fn();
    render(<CardEditDialog card={baseCard} onSave={onSave} onClose={onClose} />);

    const labelsInput = screen.getByDisplayValue("release, urgent");
    await userEvent.clear(labelsInput);
    await userEvent.type(labelsInput, "  backend , release  ,, release ");

    await userEvent.click(screen.getByRole("button", { name: /save changes/i }));

    expect(onSave).toHaveBeenCalledTimes(1);
    expect(onSave).toHaveBeenCalledWith(
      expect.objectContaining({
        id: "card-1",
        labels: ["backend", "release"],
        priority: "high",
        due_date: "2026-12-31",
        assignee: "alice",
      })
    );
  });

  it("closes when the user clicks cancel", async () => {
    const onClose = vi.fn();
    render(<CardEditDialog card={baseCard} onSave={vi.fn()} onClose={onClose} />);

    await userEvent.click(screen.getByRole("button", { name: /cancel/i }));
    expect(onClose).toHaveBeenCalled();
  });

  it("clears optional fields when the inputs are emptied", async () => {
    const onSave = vi.fn();
    render(<CardEditDialog card={baseCard} onSave={onSave} onClose={vi.fn()} />);

    await userEvent.selectOptions(screen.getByLabelText(/Priority/i), "");
    await userEvent.clear(screen.getByDisplayValue("alice"));

    await userEvent.click(screen.getByRole("button", { name: /save changes/i }));

    expect(onSave).toHaveBeenCalledWith(
      expect.objectContaining({
        priority: null,
        assignee: null,
      })
    );
  });
});
