// API client dùng chung. Type sinh từ OpenAPI vào src/api/types.gen.ts (không sửa tay).
export async function apiGet<T>(path: string): Promise<T> {
  return apiRequest<T>(path);
}

export class ApiError extends Error {
  constructor(public code: string, message: string, public detail: Record<string, unknown> = {}) {
    super(message);
  }
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    throw new ApiError(detail?.code ?? `HTTP_${res.status}`,
      detail?.message_vi ?? (res.status === 404 ? "Phiên không tồn tại hoặc khung phiên chưa được kết nối." : "Không thực hiện được yêu cầu. Vui lòng thử lại."),
      detail?.detail ?? {});
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export function apiPost<T>(path: string, body: unknown, signal?: AbortSignal) {
  return apiRequest<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });
}
