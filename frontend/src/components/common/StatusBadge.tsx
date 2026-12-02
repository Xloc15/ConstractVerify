import { CheckCircle2, CircleHelp, MinusCircle, Sparkles } from "lucide-react";

export type StatusTone = "confirmed" | "found" | "review" | "missing" | "derived";

const ICON = { confirmed: CheckCircle2, found: CheckCircle2, review: CircleHelp, missing: MinusCircle, derived: Sparkles } as const;

/** Nhãn trạng thái một số liệu, dùng chung cho màn kiểm tra hợp đồng vay và thuê nhà.
 *  Xanh: đã có trong hợp đồng / đã xác nhận · Cam: cần đối chiếu · Xám: hợp đồng không ghi. */
export default function StatusBadge({ tone, label }: { tone: StatusTone; label: string }) {
  const Icon = ICON[tone];
  return <span className={`status-badge ${tone}`}><Icon size={14} aria-hidden="true" />{label}</span>;
}

type FieldLike = { confirmed?: boolean | null; source?: string | null; status?: string | null; data_state?: string | null; confidence?: number | null };

/** Tông màu cho một thẻ số liệu của hợp đồng vay (ConfirmView.fields). */
export function loanFieldTone(f: FieldLike, threshold?: number | null): StatusTone {
  if (f.confirmed) return "confirmed";
  if (f.source === "derived") return "derived";
  const state = f.data_state ?? f.status ?? "";
  if (["not_found", "not_stated", "blank", "not_applicable"].includes(state)) return "missing";
  if (["ambiguous", "partial", "conflicting", "unreadable"].includes(state)) return "review";
  if (threshold != null && f.confidence != null && f.confidence < threshold) return "review";
  return "found";
}
