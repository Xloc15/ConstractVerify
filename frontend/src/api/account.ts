import type { components } from "./types.gen";
import { apiRequest } from "./client";

export type AuthState = components["schemas"]["AuthState"];
export type AuthUser = components["schemas"]["AuthUser"];
export type HistoryItem = components["schemas"]["HistoryItem"];
export type HistoryList = components["schemas"]["HistoryList"];
export type HistoryDetail = components["schemas"]["HistoryDetail"];

const json = (method: string, body?: unknown): RequestInit => ({
  method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body),
});

export const authMe = () => apiRequest<AuthState>("/auth/me");
export const devLogin = (name: string) => apiRequest<AuthState>("/auth/dev-login", json("POST", { name }));
export const logout = () => apiRequest<void>("/auth/logout", { method: "POST" });
export const deleteAccount = () => apiRequest<void>("/auth/me", { method: "DELETE" });
/** Chuyển cả trang sang Google; sau khi đăng nhập, backend đưa người dùng về `returnTo`. */
export const googleLoginUrl = (returnTo: string) => `/api/auth/google/start?return_to=${encodeURIComponent(returnTo)}`;

export const saveHistory = (sessionId: string) => apiRequest<HistoryItem>("/history", json("POST", { session_id: sessionId, consent: true }));
export const listHistory = (signal?: AbortSignal) => apiRequest<HistoryList>("/history", { signal });
export const historyDetail = (id: string, signal?: AbortSignal) => apiRequest<HistoryDetail>(`/history/${encodeURIComponent(id)}`, { signal });
export const deleteHistory = (id: string) => apiRequest<void>(`/history/${encodeURIComponent(id)}`, { method: "DELETE" });
