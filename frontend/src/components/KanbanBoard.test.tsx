import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { KanbanBoard } from "@/components/KanbanBoard";
import { initialData } from "@/lib/kanban";

const mockFetch = () =>
  vi.fn(async (url: string, options?: RequestInit) => {
    const u = url.toString();
    if (u.includes("/ai/chat")) {
      return new Response(
        JSON.stringify({
          reply: "Mock AI reply",
          board_changed: false,
          board: initialData,
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }
      );
    }
    return new Response(
      JSON.stringify(
        options?.method === "PUT" ? JSON.parse(options.body as string) : initialData
      ),
      {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }
    );
  });

const getFirstColumn = async () => (await screen.findAllByTestId(/column-/i))[0];

describe("KanbanBoard", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", mockFetch());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders five columns", async () => {
    render(<KanbanBoard />);
    expect(await screen.findAllByTestId(/column-/i)).toHaveLength(5);
  });

  it("renames a column", async () => {
    render(<KanbanBoard />);
    const column = await getFirstColumn();
    const input = within(column).getByLabelText("Column title");
    await userEvent.clear(input);
    await userEvent.type(input, "New Name");
    expect(input).toHaveValue("New Name");
  });

  it("adds and removes a card", async () => {
    render(<KanbanBoard />);
    const column = await getFirstColumn();
    const addButton = within(column).getByRole("button", {
      name: /add a card/i,
    });
    await userEvent.click(addButton);

    const titleInput = within(column).getByPlaceholderText(/card title/i);
    await userEvent.type(titleInput, "New card");
    const detailsInput = within(column).getByPlaceholderText(/details/i);
    await userEvent.type(detailsInput, "Notes");

    await userEvent.click(within(column).getByRole("button", { name: /add card/i }));

    expect(within(column).getByText("New card")).toBeInTheDocument();

    const deleteButton = within(column).getByRole("button", {
      name: /delete new card/i,
    });
    await userEvent.click(deleteButton);

    expect(within(column).queryByText("New card")).not.toBeInTheDocument();
  });

  it("shows an error when the board cannot load", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(null, { status: 500 }))
    );

    render(<KanbanBoard />);

    expect(await screen.findByRole("heading", { name: /board unavailable/i })).toBeVisible();
  });

  it("submits a chat message and shows the assistant reply", async () => {
    render(<KanbanBoard />);
    await screen.findAllByTestId(/column-/i);

    await userEvent.type(screen.getByTestId("ai-chat-input"), "Hello AI");
    await userEvent.click(screen.getByRole("button", { name: /^send$/i }));

    await waitFor(() => {
      expect(screen.getByTestId("ai-chat-messages")).toHaveTextContent("Mock AI reply");
    });
    expect(screen.getByTestId("ai-chat-messages")).toHaveTextContent("Hello AI");
  });

  it("refreshes the board when the AI returns an updated board", async () => {
    const renamedBoard = {
      ...initialData,
      columns: initialData.columns.map((column, index) =>
        index === 0 ? { ...column, title: "AI Chat Rename" } : column
      ),
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, options?: RequestInit) => {
        const u = url.toString();
        if (u.includes("/ai/chat")) {
          return new Response(
            JSON.stringify({
              reply: "Renamed.",
              board_changed: true,
              board: renamedBoard,
            }),
            {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }
          );
        }
        return new Response(
          JSON.stringify(
            options?.method === "PUT" ? JSON.parse(options.body as string) : initialData
          ),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }
        );
      })
    );

    render(<KanbanBoard />);
    const column = await getFirstColumn();

    await userEvent.type(screen.getByTestId("ai-chat-input"), "Rename backlog");
    await userEvent.click(screen.getByRole("button", { name: /^send$/i }));

    await waitFor(() => {
      expect(within(column).getByLabelText("Column title")).toHaveValue("AI Chat Rename");
    });
  });
});
