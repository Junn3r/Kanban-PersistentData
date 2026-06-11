import { expect, test } from "@playwright/test";
import boardEmptyDiscovery from "./fixtures/board-empty-discovery.json";
import initialBoard from "./fixtures/initial-board.json";

const signIn = async (page: import("@playwright/test").Page) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password", { exact: true }).fill("password");
  await page.getByRole("button", { name: /^sign in$/i }).click();
  await expect(page.getByLabel(/board title/i)).toBeVisible();
};

const resetDefaultBoard = async (
  request: import("@playwright/test").APIRequestContext,
  board: unknown
) => {
  const put = await request.put("/api/users/user/board", {
    data: board,
    headers: { "Content-Type": "application/json" },
  });
  expect(put.ok()).toBeTruthy();
};

const getBoardId = async (
  request: import("@playwright/test").APIRequestContext
) => {
  // Log in via the API to get a session, then list boards.
  const login = await request.post("/api/auth/login", {
    data: { username: "user", password: "password" },
    headers: { "Content-Type": "application/json" },
  });
  expect(login.ok()).toBeTruthy();
  const boards = await request.get("/api/boards");
  expect(boards.ok()).toBeTruthy();
  const payload = (await boards.json()) as Array<{ id: number }>;
  return payload[0].id;
};

test("requires sign in before showing the kanban board", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
  await expect(page.getByLabel(/board title/i)).not.toBeVisible();
});

test("keeps invalid credentials on the login screen", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("wrong");
  await page.getByLabel("Password", { exact: true }).fill("wrongpassword");
  await page.getByRole("button", { name: /^sign in$/i }).click();
  await expect(
    page.getByText(/invalid username or password/i)
  ).toBeVisible();
  await expect(page.getByLabel(/board title/i)).not.toBeVisible();
});

test("loads the kanban board", async ({ page }) => {
  await signIn(page);
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(5);
});

test("adds a card to a column", async ({ page }) => {
  const cardTitle = `Playwright card ${Date.now()}`;

  await signIn(page);
  const firstColumn = page.locator('[data-testid^="column-"]').first();
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill(cardTitle);
  await firstColumn.getByPlaceholder("Details").fill("Added via e2e.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText(cardTitle)).toBeVisible();
});

test("persists a column rename after reload", async ({ page }) => {
  const columnName = `Persisted ${Date.now()}`;

  await signIn(page);
  const firstColumn = page.locator('[data-testid^="column-"]').first();
  const titleInput = firstColumn.getByLabel("Column title");
  const saveRequest = page.waitForResponse(
    (response) =>
      /\/api\/boards\/\d+$/.test(response.url()) &&
      response.request().method() === "PUT"
  );
  await titleInput.fill(columnName);
  await saveRequest;

  await page.reload();

  await expect(
    page.locator('[data-testid^="column-"]').first().getByLabel("Column title")
  ).toHaveValue(columnName);
});

test("moves a card between columns", async ({ page, request }) => {
  await resetDefaultBoard(request, initialBoard);

  await signIn(page);
  const card = page.getByTestId("card-card-1");
  const targetColumn = page.getByTestId("column-col-review");
  await card.scrollIntoViewIfNeeded();
  await targetColumn.scrollIntoViewIfNeeded();

  const cardBox = await card.boundingBox();
  const reviewBox = await targetColumn.boundingBox();
  if (!cardBox || !reviewBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  const targetX = reviewBox.x + reviewBox.width / 2;
  const targetY =
    reviewBox.y + Math.min(reviewBox.height * 0.58, reviewBox.height - 40);

  await page.mouse.move(
    cardBox.x + cardBox.width / 2,
    cardBox.y + cardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(targetX, targetY, { steps: 45 });
  await page.mouse.up();

  await expect(targetColumn.getByTestId("card-card-1")).toBeVisible();
});

test("allows dropping into an empty column", async ({ page, request }) => {
  await resetDefaultBoard(request, boardEmptyDiscovery);

  await page.setViewportSize({ width: 1920, height: 1080 });

  await signIn(page);

  const backlogColumn = page.getByTestId("column-col-backlog");
  const discoveryColumn = page.getByTestId("column-col-discovery");
  const card = page.getByTestId("card-card-1");
  const dropHint = discoveryColumn.getByText("Drop a card here");

  await card.scrollIntoViewIfNeeded();
  await discoveryColumn.scrollIntoViewIfNeeded();
  await expect(dropHint).toBeVisible();

  const cardBox = await card.boundingBox();
  const dropBox = await dropHint.boundingBox();
  if (!cardBox || !dropBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  const targetX = dropBox.x + dropBox.width / 2;
  const targetY =
    dropBox.y + Math.min(dropBox.height * 0.55, dropBox.height - 8);

  await page.mouse.move(
    cardBox.x + cardBox.width / 2,
    cardBox.y + cardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(targetX, targetY, { steps: 45 });
  await page.mouse.up();

  await expect(discoveryColumn.getByTestId("card-card-1")).toBeVisible();
  await expect(backlogColumn.getByTestId("card-card-1")).toHaveCount(0);
});

test("logs out and returns to the login screen", async ({ page }) => {
  await signIn(page);
  await page.getByRole("button", { name: /log out/i }).click();
  await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
  await expect(page.getByLabel(/board title/i)).not.toBeVisible();
});

test("shows a mocked AI reply in the chat sidebar", async ({ page, request }) => {
  const boardId = await getBoardId(request);
  let boardSnapshot: unknown = null;

  await page.route(`**/api/boards/${boardId}`, async (route, requestObj) => {
    const response = await route.fetch();
    const body = await response.text();
    if (requestObj.method() === "GET") {
      try {
        const parsed = JSON.parse(body) as { board?: unknown };
        boardSnapshot = parsed.board ?? null;
      } catch {
        /* ignore */
      }
    }
    await route.fulfill({
      status: response.status(),
      headers: response.headers(),
      body,
    });
  });

  await page.route(`**/api/boards/${boardId}/ai/chat`, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        reply: "Mock AI says hello.",
        board_changed: false,
        board: boardSnapshot,
      }),
    });
  });

  await signIn(page);
  await page.getByTestId("ai-chat-input").fill("Hi");
  await page.getByRole("button", { name: /^send$/i }).click();
  await expect(page.getByTestId("ai-chat-messages")).toContainText(
    "Mock AI says hello."
  );
});

test("applies a mocked AI board update in the UI", async ({ page, request }) => {
  const boardId = await getBoardId(request);
  let boardSnapshot: Record<string, unknown> | null = null;

  await page.route(`**/api/boards/${boardId}`, async (route, requestObj) => {
    const response = await route.fetch();
    const body = await response.text();
    if (requestObj.method() === "GET") {
      try {
        const parsed = JSON.parse(body) as { board?: Record<string, unknown> };
        boardSnapshot = parsed.board ?? null;
      } catch {
        /* ignore */
      }
    }
    await route.fulfill({
      status: response.status(),
      headers: response.headers(),
      body,
    });
  });

  await page.route(`**/api/boards/${boardId}/ai/chat`, async (route) => {
    const b = boardSnapshot;
    if (!b || !Array.isArray(b.columns)) {
      await route.fulfill({ status: 500, body: "missing board snapshot" });
      return;
    }
    const columns = (b.columns as Record<string, unknown>[]).map((col, index) =>
      index === 0 ? { ...col, title: "E2E AI Column" } : col
    );
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        reply: "Renamed first column.",
        board_changed: true,
        board: { ...b, columns },
      }),
    });
  });

  await signIn(page);
  await page.getByTestId("ai-chat-input").fill("Rename first column");
  await page.getByRole("button", { name: /^send$/i }).click();
  await expect(
    page.locator('[data-testid^="column-"]').first().getByLabel("Column title")
  ).toHaveValue("E2E AI Column");
});

test("registers a new user and lands on their fresh board", async ({ page }) => {
  const username = `e2e${Date.now().toString(36)}`;

  await page.goto("/");
  await page.getByRole("button", { name: /create one/i }).click();
  await page.getByLabel(/^username/i).fill(username);
  await page.getByLabel(/^password/i).fill("supersecret");
  await page.getByRole("button", { name: /create account/i }).click();

  await expect(page.getByLabel(/board title/i)).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]').first()).toBeVisible();
});

test("creates and switches between multiple boards for the same user", async ({
  page,
}) => {
  await signIn(page);

  await page.getByTestId("board-switcher").getByRole("button").first().click();
  await page.getByPlaceholder(/new board title/i).fill("Second board");
  await page.getByRole("button", { name: /create board/i }).click();

  await expect(page.getByLabel("Board title", { exact: true })).toHaveValue(
    "Second board"
  );
});
