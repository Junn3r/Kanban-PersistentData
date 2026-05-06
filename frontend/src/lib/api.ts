import type { BoardData } from "@/lib/kanban";

export type ChatTurn = {
  role: "user" | "assistant";
  content: string;
};

export type AiChatResponse = {
  reply: string;
  board_changed: boolean;
  board: BoardData;
};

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

export const sendAiChat = async (
  username: string,
  message: string,
  history: ChatTurn[]
): Promise<AiChatResponse> => {
  const response = await fetch(`/api/users/${username}/ai/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ message, history }),
  });

  if (!response.ok) {
    let detail = "Unable to reach AI.";
    try {
      const payload = (await response.json()) as { detail?: unknown };
      if (typeof payload.detail === "string") {
        detail = payload.detail;
      } else if (payload.detail !== undefined) {
        detail = JSON.stringify(payload.detail);
      }
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }

  return response.json();
};
