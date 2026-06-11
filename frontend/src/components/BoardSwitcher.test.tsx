import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { BoardSwitcher } from "@/components/BoardSwitcher";
import type { BoardSummary } from "@/lib/api";

const sampleBoards: BoardSummary[] = [
  {
    id: 1,
    title: "Roadmap",
    column_count: 5,
    card_count: 8,
    created_at: "2026-06-01",
    updated_at: "2026-06-08",
  },
  {
    id: 2,
    title: "Marketing",
    column_count: 3,
    card_count: 4,
    created_at: "2026-06-02",
    updated_at: "2026-06-08",
  },
];

describe("BoardSwitcher", () => {
  it("lists available boards and lets the user pick one", async () => {
    const onSelect = vi.fn();
    render(
      <BoardSwitcher
        boards={sampleBoards}
        currentBoardId={1}
        onSelect={onSelect}
        onCreate={vi.fn()}
      />
    );

    await userEvent.click(screen.getByRole("button", { name: /Roadmap/i }));
    expect(await screen.findByRole("listbox")).toBeVisible();
    await userEvent.click(screen.getByRole("option", { name: /Marketing/i }));
    expect(onSelect).toHaveBeenCalledWith(2);
  });

  it("creates a board through the inline form", async () => {
    const onCreate = vi.fn().mockResolvedValue(undefined);
    render(
      <BoardSwitcher
        boards={sampleBoards}
        currentBoardId={1}
        onSelect={vi.fn()}
        onCreate={onCreate}
      />
    );

    await userEvent.click(screen.getByRole("button", { name: /Roadmap/i }));
    const input = await screen.findByPlaceholderText(/new board title/i);
    await userEvent.type(input, "Engineering");
    await userEvent.click(screen.getByRole("button", { name: /create board/i }));

    expect(onCreate).toHaveBeenCalledWith("Engineering");
  });

  it("offers delete only when more than one board exists", async () => {
    const onDelete = vi.fn();
    const { rerender } = render(
      <BoardSwitcher
        boards={sampleBoards}
        currentBoardId={1}
        onSelect={vi.fn()}
        onCreate={vi.fn()}
        onDelete={onDelete}
      />
    );
    await userEvent.click(screen.getByRole("button", { name: /Roadmap/i }));
    expect(screen.getByLabelText(/Delete board Roadmap/i)).toBeVisible();

    rerender(
      <BoardSwitcher
        boards={[sampleBoards[0]]}
        currentBoardId={1}
        onSelect={vi.fn()}
        onCreate={vi.fn()}
        onDelete={onDelete}
      />
    );
    expect(screen.queryByLabelText(/Delete board Roadmap/i)).not.toBeInTheDocument();
  });
});
