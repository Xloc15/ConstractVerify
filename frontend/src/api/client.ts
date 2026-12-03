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
  const controller = new AbortController();
  const abort = () => controller.abort();
  init.signal?.addEventListener("abort", abort, { once: true });
  if (init.signal?.aborted) controller.abort();
  const timer = setTimeout(abort, path.includes("/confirm") ? 30000 : 600000);
  let res: Response;
  try { res = await fetch(`/api${path}`, { ...init, signal: controller.signal }); }
  catch (error) { if (controller.signal.aborted && !init.signal?.aborted) throw new ApiError("REQUEST_TIMEOUT", "Máy chủ chưa phản hồi. Dữ liệu trên màn hình vẫn được giữ; hãy kiểm tra trạng thái trước khi gửi lại."); throw error; }
  finally { clearTimeout(timer); init.signal?.removeEventListener("abort", abort); }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    throw new ApiError(detail?.code ?? `HTTP_${res.status}`,
      detail?.message_vi ?? (res.status === 404 ? "Phiên không tồn tại hoặc khung phiên chưa được kết nối."
        : res.status === 413 ? "Tệp quá lớn, máy chủ từ chối nhận. Hãy bỏ bớt tệp hoặc nén PDF/ảnh rồi thử lại."
        : "Không thực hiện được yêu cầu. Vui lòng thử lại."),
      detail?.detail ?? {});
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export function apiPost<T>(path: string, body: unknown, signal?: AbortSignal) {
  return apiRequest<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });
}
