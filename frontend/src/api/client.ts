// API client dùng chung. Type sinh từ OpenAPI vào src/api/types.gen.ts (không sửa tay).
export async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`/api${path}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as T;
}
