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

export type CurrentUser = {
  id: number;
  username: string;
  display_name: string;
  email?: string | null;
};

export type BoardSummary = {
  id: number;
  title: string;
  column_count: number;
  card_count: number;
  created_at: string;
  updated_at: string;
};

export type BoardEnvelope = {
  id: number;
  title: string;
  board: BoardData;
  created_at: string;
  updated_at: string;
};

const jsonHeaders = {
  "Content-Type": "application/json",
};

const credentials: RequestCredentials = "include";

const parseErrorDetail = async (response: Response, fallback: string): Promise<string> => {
  try {
    const payload = (await response.json()) as { detail?: unknown };
    if (typeof payload.detail === "string") {
      return payload.detail;
    }
    if (payload.detail !== undefined) {
      return JSON.stringify(payload.detail);
    }
  } catch {
    /* ignore */
  }
  return fallback;
};

// ---------- Auth ----------

export const registerUser = async (
  body: {
    username: string;
    password: string;
    display_name?: string;
    email?: string;
  }
): Promise<CurrentUser> => {
  const response = await fetch("/api/auth/register", {
    method: "POST",
    headers: jsonHeaders,
    credentials,
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response, "Registration failed."));
  }
  return response.json();
};

export const loginUser = async (
  username: string,
  password: string
): Promise<CurrentUser> => {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: jsonHeaders,
    credentials,
    body: JSON.stringify({ username, password }),
  });
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response, "Login failed."));
  }
  return response.json();
};

export const logoutUser = async (): Promise<void> => {
  await fetch("/api/auth/logout", { method: "POST", credentials });
};

export const fetchCurrentUser = async (): Promise<CurrentUser | null> => {
  const response = await fetch("/api/auth/me", { credentials });
  if (response.status === 401) {
    return null;
  }
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response, "Failed to load profile."));
  }
  return response.json();
};

// ---------- Boards ----------

export const listBoards = async (): Promise<BoardSummary[]> => {
  const response = await fetch("/api/boards", { credentials });
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response, "Unable to load boards."));
  }
  return response.json();
};

export const createBoardForUser = async (title: string): Promise<BoardEnvelope> => {
  const response = await fetch("/api/boards", {
    method: "POST",
    headers: jsonHeaders,
    credentials,
    body: JSON.stringify({ title }),
  });
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response, "Unable to create board."));
  }
  return response.json();
};

export const readBoardEnvelope = async (
  boardId: number
): Promise<BoardEnvelope> => {
  const response = await fetch(`/api/boards/${boardId}`, { credentials });
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response, "Unable to load board."));
  }
  return response.json();
};

export const updateBoardEnvelope = async (
  boardId: number,
  body: { title?: string; board?: BoardData }
): Promise<BoardEnvelope> => {
  const response = await fetch(`/api/boards/${boardId}`, {
    method: "PUT",
    headers: jsonHeaders,
    credentials,
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response, "Unable to save board."));
  }
  return response.json();
};

export const deleteBoardById = async (boardId: number): Promise<void> => {
  const response = await fetch(`/api/boards/${boardId}`, {
    method: "DELETE",
    credentials,
  });
  if (!response.ok && response.status !== 204) {
    throw new Error(await parseErrorDetail(response, "Unable to delete board."));
  }
};

export const sendAiChatToBoard = async (
  boardId: number,
  message: string,
  history: ChatTurn[]
): Promise<AiChatResponse> => {
  const response = await fetch(`/api/boards/${boardId}/ai/chat`, {
    method: "POST",
    headers: jsonHeaders,
    credentials,
    body: JSON.stringify({ message, history }),
  });
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response, "Unable to reach AI."));
  }
  return response.json();
};

// ---------- Legacy single-board accessors (kept for tests / old callers) ----------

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
    headers: jsonHeaders,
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
    headers: jsonHeaders,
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
