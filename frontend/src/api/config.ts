import type { components } from "./types.gen";
import { apiGet } from "./client";

// Cấu hình cho UI (GET /api/config). Không viết cứng giới hạn tệp hay TTL (Design.md §14).
export type AppConfig = components["schemas"]["AppConfig"];

// Giá trị dự phòng khi chưa gọi được API; phải khớp mặc định của backend (session_api.AppConfig).
export const DEFAULT_LIMITS = { max_pages: 10, max_upload_mb: 30, session_ttl_min: 30 } as const;

export type Limits = { max_pages: number; max_upload_mb: number; session_ttl_min: number };

export async function loadLimits(): Promise<Limits> {
  try {
    const c = await apiGet<AppConfig>("/config");
    return {
      max_pages: c.max_pages ?? DEFAULT_LIMITS.max_pages,
      max_upload_mb: c.max_upload_mb ?? DEFAULT_LIMITS.max_upload_mb,
      session_ttl_min: c.session_ttl_min,
    };
  } catch {
    return { ...DEFAULT_LIMITS };
  }
}

// Định dạng nhận (Design.md §9.1, D13). Word không nhận trong MVP.
export const ACCEPT = "image/jpeg,image/png,image/heic,image/heif,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.pdf";
const OK_EXT = /\.(jpe?g|png|heic|heif|pdf)$/i;
const WORD_EXT = /\.(docx?|odt|rtf)$/i;

// Vượt giới hạn mỗi lượt tải: quá số tệp, hoặc quá tổng dung lượng (kèm các tệp tự nó đã quá giới hạn).
export type LimitProblem =
  | { kind: "files"; count: number }
  | { kind: "size"; bytes: number; oversized: string[] };
export function limitProblem(files: File[], limits: Limits): LimitProblem | null {
  if (files.length > limits.max_pages) return { kind: "files", count: files.length };
  const max = limits.max_upload_mb * 1024 * 1024;
  const bytes = files.reduce((sum, f) => sum + f.size, 0);
  if (bytes <= max) return null;
  return { kind: "size", bytes, oversized: files.filter(f => f.size > max).map(f => f.name) };
}

export type FileCheck = "ok" | "word" | "type";
export function checkFile(file: File): FileCheck {
  if (WORD_EXT.test(file.name)) return "word";
  return OK_EXT.test(file.name) || /^image\/(jpeg|png|heic|heif)$/.test(file.type) || file.type === "application/pdf"
    ? "ok" : "type";
}
