import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { ui } from "../../i18n/intake";
import { fieldLabel } from "../../i18n/errors";

/** A local draft never changes the submitted payload until Save. */
export default function DraftEditor<T>({ label, value, onSave, onEditing, children, compact = false, extraAction }: {
  compact?: boolean; label: string; value: T; onSave: (value: T) => void;
  /** Nút đặt cùng hàng với "Sửa" (ví dụ "Đúng"); ẩn khi đang sửa. */
  extraAction?: ReactNode;
  onEditing?: (active: boolean) => void;
  children: (draft: T, setDraft: (draft: T) => void) => ReactNode;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(value);
  const id = useId();
  const callback = useRef(onEditing); callback.current = onEditing;
  useEffect(() => () => callback.current?.(false), []);
  function finish(save: boolean) {
    if (save) {
      const inputs = Array.from(document.getElementById(id)?.parentElement?.querySelectorAll("input") ?? []);
      if (inputs.some(input => !input.reportValidity())) return;
      onSave(draft);
    }
    setEditing(false); onEditing?.(false);
  }
  return <section className="draft-editor" aria-labelledby={id} onKeyDown={e => {
    if (!editing) return;
    if (e.key === "Escape") { e.stopPropagation(); finish(false); }
    if (e.key === "Enter" && e.target instanceof HTMLInputElement) { e.preventDefault(); finish(true); }
  }}><h3 id={id} hidden={compact}>{label}</h3>
    {editing ? <><div className="stack">{children(draft, setDraft)}</div><div className="actions">
      <button type="button" onClick={() => finish(true)}>{ui.save}</button><button type="button" onClick={() => finish(false)}>{ui.cancel}</button>
    </div></> : <><pre hidden={compact} className="value-summary">{value == null ? ui.noValue : summarize(value)}</pre><div className="edit-actions"><button type="button" aria-label={ui.edit(label)} onClick={() => { setDraft(structuredClone(value)); setEditing(true); onEditing?.(true); }}>{ui.editLabel}</button>{extraAction}</div></>}
  </section>;
}

// Khóa nội bộ (mã khoản, mã trích xuất…) không có ý nghĩa với người dùng nên không hiển thị.
const HIDDEN_KEYS = new Set(["id", "extraction_id", "clause_id", "bbox", "evidence", "confidence", "raw_text", "nature_reason"]);
const PERCENT_KEYS = new Set(["rate", "fee_rate", "percent"]);

/** Diễn đạt một giá trị có cấu trúc thành câu dễ đọc, ví dụ "Số tiền: 500.000 · Bên trả: Người vay". */
export function summarize(value: unknown): string {
  if (Array.isArray(value)) return value.length ? value.map(summarize).join("\n") : ui.noValue;
  if (value != null && typeof value === "object") return Object.entries(value)
    .filter(([key, v]) => v != null && !HIDDEN_KEYS.has(key) && key in ui.valueLabels)
    .map(([key, v]) => `${ui.valueLabels[key]}: ${PERCENT_KEYS.has(key) && v !== "" && Number.isFinite(Number(v)) ? (Number(v) * 100).toLocaleString("vi-VN", { maximumFractionDigits: 8 }) + "%" : summarize(v)}`)
    .join(" · ") || ui.noValue;
  if (typeof value === "number") return value.toLocaleString("vi-VN");
  if (typeof value === "string" && /^(fields\.|money_items|unaccounted)/.test(value)) return fieldLabel(value);
  return ui.valueLabels[String(value)] ?? String(value);
}
