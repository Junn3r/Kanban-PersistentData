import type { BoardData } from "@/lib/kanban";

export const readBoard = async (username: string): Promise<BoardData> => {
  const response = await fetch(`/api/users/${username}/board`);

  if (!response.ok) {
    throw new Error("Unable to load board.");
  }

  return response.json();
};

export const updateBoard = async (
  username: string,
  board: BoardData
): Promise<BoardData> => {
  const response = await fetch(`/api/users/${username}/board`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(board),
  });

  if (!response.ok) {
    throw new Error("Unable to save board.");
  }

  return response.json();
};
