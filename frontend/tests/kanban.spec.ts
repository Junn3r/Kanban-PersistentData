import { expect, test } from "@playwright/test";

const signIn = async (page: import("@playwright/test").Page) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("password");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
};

test("requires sign in before showing the kanban board", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).not.toBeVisible();
});

test("keeps invalid credentials on the login screen", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("wrong");
  await page.getByLabel("Password").fill("wrong");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(
    page.getByText("Use username user and password password.")
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).not.toBeVisible();
});

test("loads the kanban board", async ({ page }) => {
  await signIn(page);
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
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
      response.url().includes("/api/users/user/board") &&
      response.request().method() === "PUT"
  );
  await titleInput.fill(columnName);
  await saveRequest;

  await page.reload();
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("password");
  await page.getByRole("button", { name: /sign in/i }).click();

  await expect(
    page.locator('[data-testid^="column-"]').first().getByLabel("Column title")
  ).toHaveValue(columnName);
});

test("moves a card between columns", async ({ page }) => {
  await signIn(page);
  const card = page.getByTestId("card-card-1");
  const targetColumn = page.getByTestId("column-col-review");
  const cardBox = await card.boundingBox();
  const columnBox = await targetColumn.boundingBox();
  if (!cardBox || !columnBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  await page.mouse.move(
    cardBox.x + cardBox.width / 2,
    cardBox.y + cardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(
    columnBox.x + columnBox.width / 2,
    columnBox.y + 120,
    { steps: 12 }
  );
  await page.mouse.up();
  await expect(targetColumn.getByTestId("card-card-1")).toBeVisible();
});

test("allows dropping into an empty column", async ({ page }) => {
  await signIn(page);

  const discoveryColumn = page.getByTestId("column-col-discovery");
  const reviewColumn = page.getByTestId("column-col-review");
  const card = page.getByTestId("card-card-3");

  const cardBox = await card.boundingBox();
  const reviewBox = await reviewColumn.boundingBox();
  if (!cardBox || !reviewBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  // Move the only Discovery card into Review, leaving Discovery empty.
  await page.mouse.move(
    cardBox.x + cardBox.width / 2,
    cardBox.y + cardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(
    reviewBox.x + reviewBox.width / 2,
    reviewBox.y + 120,
    { steps: 12 }
  );
  await page.mouse.up();
  await expect(reviewColumn.getByTestId("card-card-3")).toBeVisible();

  // Now move it back into the (empty) Discovery column.
  const discoveryBox = await discoveryColumn.boundingBox();
  if (!discoveryBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  const movedCardBox = await reviewColumn.getByTestId("card-card-3").boundingBox();
  if (!movedCardBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  await page.mouse.move(
    movedCardBox.x + movedCardBox.width / 2,
    movedCardBox.y + movedCardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(
    discoveryBox.x + discoveryBox.width / 2,
    discoveryBox.y + 160,
    { steps: 12 }
  );
  await page.mouse.up();

  await expect(discoveryColumn.getByTestId("card-card-3")).toBeVisible();
});

test("logs out and returns to the login screen", async ({ page }) => {
  await signIn(page);
  await page.getByRole("button", { name: /log out/i }).click();
  await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).not.toBeVisible();
});
