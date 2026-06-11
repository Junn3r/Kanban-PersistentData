import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { AuthenticatedApp } from "@/components/AuthenticatedApp";
import { initialData } from "@/lib/kanban";

type FakeUser = {
  id: number;
  username: string;
  display_name: string;
};

const mockUser: FakeUser = {
  id: 1,
  username: "alice",
  display_name: "Alice",
};

const mockBoardSummary = {
  id: 11,
  title: "My Board",
  column_count: initialData.columns.length,
  card_count: Object.keys(initialData.cards).length,
  created_at: "2026-06-08T00:00:00Z",
  updated_at: "2026-06-08T00:00:00Z",
};

const mockBoardEnvelope = {
  ...mockBoardSummary,
  board: initialData,
};

const installAuthedFetch = (initiallyAuthed: boolean) => {
  let authed = initiallyAuthed;
  const fetcher = vi.fn(async (input: RequestInfo, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method ?? "GET").toUpperCase();
    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      });

    if (url.endsWith("/api/auth/me")) {
      return authed ? json(mockUser) : new Response(null, { status: 401 });
    }
    if (url.endsWith("/api/auth/login") && method === "POST") {
      authed = true;
      return json(mockUser);
    }
    if (url.endsWith("/api/auth/logout") && method === "POST") {
      authed = false;
      return json({ ok: true });
    }
    if (url.endsWith("/api/boards") && method === "GET") {
      return json([mockBoardSummary]);
    }
    if (url.match(/\/api\/boards\/\d+$/) && method === "GET") {
      return json(mockBoardEnvelope);
    }
    if (url.match(/\/api\/boards\/\d+$/) && method === "PUT") {
      return json({ ...mockBoardEnvelope, board: JSON.parse(String(init?.body)).board ?? initialData });
    }
    if (url.includes("/ai/chat")) {
      return json({ reply: "Mock", board_changed: false, board: initialData });
    }
    return json({});
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
};

describe("AuthenticatedApp", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows the login screen when no session", async () => {
    installAuthedFetch(false);
    render(<AuthenticatedApp />);

    expect(await screen.findByRole("heading", { name: /sign in/i })).toBeVisible();
    expect(screen.queryByText(/Kanban Studio/i)).not.toBeInTheDocument();
  });

  it("can switch to and back from the register form", async () => {
    installAuthedFetch(false);
    render(<AuthenticatedApp />);
    await screen.findByRole("heading", { name: /sign in/i });

    await userEvent.click(screen.getByRole("button", { name: /create one/i }));
    expect(await screen.findByRole("heading", { name: /create an account/i })).toBeVisible();

    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByRole("heading", { name: /sign in/i })).toBeVisible();
  });

  it("logs in, renders the board, and logs out back to the login screen", async () => {
    installAuthedFetch(false);
    render(<AuthenticatedApp />);

    await userEvent.type(await screen.findByLabelText(/username/i), "user");
    await userEvent.type(screen.getByLabelText(/password/i), "password");
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByLabelText(/board title/i)).toBeVisible();

    await userEvent.click(screen.getByRole("button", { name: /log out/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /sign in/i })).toBeVisible();
    });
  });

  it("shows the board immediately when a session already exists", async () => {
    installAuthedFetch(true);
    render(<AuthenticatedApp />);

    expect(await screen.findByLabelText(/board title/i)).toBeVisible();
  });
});
