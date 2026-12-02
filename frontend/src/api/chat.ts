import type { components } from "./types.gen";
import { apiRequest } from "./client";

export type ChatAnswer = components["schemas"]["ChatAnswer"];
export type ChatHistory = components["schemas"]["ChatHistory"];
export type ChatTurn = components["schemas"]["ChatTurn"];
export type ChatCitation = components["schemas"]["ChatCitation"];

const path = (id: string) => `/sessions/${encodeURIComponent(id)}/chat`;

export const chatHistory = (id: string, signal?: AbortSignal) => apiRequest<ChatHistory>(path(id), { signal });
export const askChat = (id: string, message: string, signal?: AbortSignal) => apiRequest<ChatAnswer>(path(id), {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message }), signal,
});
