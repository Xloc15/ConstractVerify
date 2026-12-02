import { useState, type ReactNode } from "react";
import { vi } from "../../i18n/vi";
import { ui } from "../../i18n/intake";

type Source = { data_state?: string | null; status: string; confidence?: number | null; raw_text?: string | null; evidence?: { quote?: string | null } | null };
export default function FieldEditor({ label, value, type = "number", source, onChange, onEditing, compact = false, extraAction }: {
  compact?: boolean; extraAction?: ReactNode; label: string; value: string | number | null; type?: string; source: Source;
  onEditing?: (active: boolean) => void;
  onChange: (value: string | number | null) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [invalid, setInvalid] = useState(false);
  function save() {
    const next = draft === "" ? null : type === "number" ? Number(draft) : draft;
    if (typeof next === "number" && (!Number.isSafeInteger(next) || next < 0)) { setInvalid(true); return; }
    setInvalid(false);
    onChange(next); setEditing(false); onEditing?.(false);
  }
  return <div className={compact ? "inline-editor" : "panel"}>{!compact && <strong>{label}</strong>}
    {editing ? <><label>{label}<input autoFocus type={type} min={type === "number" ? 0 : undefined} step={type === "number" ? 1 : undefined}
      value={draft} onChange={e => setDraft(e.target.value)} onKeyDown={e => { if (e.key === "Escape") { setEditing(false); onEditing?.(false); } if (e.key === "Enter") save(); }} /></label>
      <button type="button" onClick={save}>{ui.save}</button><button type="button" onClick={() => { setEditing(false); onEditing?.(false); }}>{ui.cancel}</button></> : <>{!compact && <p>{value == null ? "—" : typeof value === "number" ? value.toLocaleString("vi-VN") : value}</p>}
      <div className="edit-actions"><button type="button" aria-label={ui.edit(label)} onClick={() => { setDraft(value == null ? "" : String(value)); setEditing(true); onEditing?.(true); }}>{ui.editLabel}</button>{extraAction}</div></>}
    {invalid && <p role="alert">Nhập số tiền nguyên không âm trong phạm vi hỗ trợ.</p>}
    {!compact && source.status !== "found" && <span className="badge">{ui.status[source.data_state ?? source.status] ?? vi.confirm.missing}</span>}
    {!compact && (source.evidence?.quote || source.raw_text) && <><p className="muted">Nguồn trích xuất ban đầu; giá trị bạn sửa cần được đối chiếu riêng.</p><blockquote className="evidence">{source.evidence?.quote || source.raw_text}</blockquote></>}
  </div>;
}
