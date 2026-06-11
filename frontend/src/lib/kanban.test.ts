import {
  isDueDateOverdue,
  moveCard,
  priorityRank,
  type Column,
} from "@/lib/kanban";

describe("moveCard", () => {
  const baseColumns: Column[] = [
    { id: "col-a", title: "A", cardIds: ["card-1", "card-2"] },
    { id: "col-b", title: "B", cardIds: ["card-3"] },
  ];

  it("reorders cards in the same column", () => {
    const result = moveCard(baseColumns, "card-2", "card-1");
    expect(result[0].cardIds).toEqual(["card-2", "card-1"]);
  });

  it("moves cards to another column", () => {
    const result = moveCard(baseColumns, "card-2", "card-3");
    expect(result[0].cardIds).toEqual(["card-1"]);
    expect(result[1].cardIds).toEqual(["card-2", "card-3"]);
  });

  it("drops cards to the end of a column", () => {
    const result = moveCard(baseColumns, "card-1", "col-b");
    expect(result[0].cardIds).toEqual(["card-2"]);
    expect(result[1].cardIds).toEqual(["card-3", "card-1"]);
  });

  it("returns the columns unchanged when the card cannot be located", () => {
    const result = moveCard(baseColumns, "missing", "card-1");
    expect(result).toBe(baseColumns);
  });
});

describe("priorityRank", () => {
  it("orders priorities correctly", () => {
    expect(priorityRank("low")).toBeLessThan(priorityRank("medium"));
    expect(priorityRank("medium")).toBeLessThan(priorityRank("high"));
    expect(priorityRank("high")).toBeLessThan(priorityRank("urgent"));
    expect(priorityRank(null)).toBeLessThan(priorityRank("low"));
    expect(priorityRank(undefined)).toBe(0);
  });
});

describe("isDueDateOverdue", () => {
  const today = new Date(2026, 5, 8); // 2026-06-08

  it("returns false for empty / invalid input", () => {
    expect(isDueDateOverdue(null, today)).toBe(false);
    expect(isDueDateOverdue(undefined, today)).toBe(false);
    expect(isDueDateOverdue("garbage", today)).toBe(false);
  });

  it("returns true for past dates", () => {
    expect(isDueDateOverdue("2026-06-01", today)).toBe(true);
    expect(isDueDateOverdue("2025-12-31", today)).toBe(true);
  });

  it("returns false for today and future dates", () => {
    expect(isDueDateOverdue("2026-06-08", today)).toBe(false);
    expect(isDueDateOverdue("2026-07-15", today)).toBe(false);
  });
});
