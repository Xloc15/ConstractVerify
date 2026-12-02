import type { components } from "./types.gen";
import { apiRequest } from "./client";

export type ChatAnswer = components["schemas"]["ChatAnswer"];
/** Phiên khách (/sessions/{id}/chat) và bản ghi lịch sử (/history/{id}/chat) cùng dạng này. */
export type ChatHistory = { turns?: ChatTurn[]; questions_left: number };
export type ChatTurn = components["schemas"]["ChatTurn"];
export type ChatCitation = components["schemas"]["ChatCitation"];

// `chatPath`: "/sessions/{id}/chat" (phiên khách) hoặc "/history/{id}/chat" (bản ghi đã lưu).
export const chatHistory = (chatPath: string, signal?: AbortSignal) => apiRequest<ChatHistory>(chatPath, { signal });
export const askChat = (chatPath: string, message: string, signal?: AbortSignal) => apiRequest<ChatAnswer>(chatPath, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message }), signal,
});
