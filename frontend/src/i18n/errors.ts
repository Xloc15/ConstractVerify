import { ApiError } from "../api/client";
import { ui } from "./intake";

export function fieldLabel(path: string): string {
  return ui.fieldLabels[path] ?? ({ "fields.principal_in_words": "Số tiền bằng chữ", "fields.term": "Kỳ hạn vay", "fields.prepayment": "Trả trước hạn", "fields.late_interest": "Lãi chậm trả", "fields.breach_penalty": "Phạt vi phạm" } as Record<string, string>)[path]
    ?? (path.startsWith("money_items") ? "Khoản thu cần xác nhận" : path.startsWith("unaccounted") ? "Số tiền cần làm rõ" : "Thông tin cần đối chiếu");
}
export function readableMessage(message: string): string {
  return message.replace(/(?:fields\.[a-z_]+|money_items(?:\[[^\]]+\]|\.[\w]+)?|unaccounted(?:_amounts|_decisions)?(?:\[[^\]]+\])?)/g, fieldLabel);
}
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return readableMessage(error.message);
  if (error instanceof TypeError) return "Không kết nối được máy chủ. Hãy kiểm tra kết nối và thử lại.";
  return error instanceof Error ? readableMessage(error.message) : "Không thực hiện được yêu cầu. Hãy thử lại.";
}
