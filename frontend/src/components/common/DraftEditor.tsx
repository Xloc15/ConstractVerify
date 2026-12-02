import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { ui } from "../../i18n/intake";

/** A local draft never changes the submitted payload until Save. */
export default function DraftEditor<T>({ label, value, onSave, onEditing, children, compact = false }: {
  compact?: boolean; label: string; value: T; onSave: (value: T) => void;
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
    </div></> : <><pre hidden={compact} className="value-summary">{value == null ? ui.noValue : summarize(value)}</pre><button type="button" aria-label={ui.edit(label)} onClick={() => { setDraft(structuredClone(value)); setEditing(true); onEditing?.(true); }}>{ui.editLabel}</button></>}
  </section>;
}

export function summarize(value: unknown): string {
  if (Array.isArray(value)) return value.length ? value.map(summarize).join("\n") : ui.noValue;
  if (value != null && typeof value === "object") return Object.entries(value).filter(([, v]) => v != null).map(([key, v]) => `${ui.valueLabels[key] ?? key}: ${["rate", "fee_rate"].includes(key) && v !== "" && Number.isFinite(Number(v)) ? (Number(v) * 100).toLocaleString("vi-VN", { maximumFractionDigits: 8 }) + "%" : summarize(v)}`).join(" · ");
  if (typeof value === "number") return value.toLocaleString("vi-VN");
  return ui.valueLabels[String(value)] ?? String(value);
}
