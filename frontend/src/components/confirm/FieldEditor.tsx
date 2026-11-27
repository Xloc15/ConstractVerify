import { vi } from "../../i18n/vi";

type Source = { status: string; confidence?: number | null; raw_text?: string | null; evidence?: { quote?: string | null } | null };
export default function FieldEditor({ label, value, type = "number", source, onChange }: {
  label: string; value: string | number | null; type?: string; source: Source;
  onChange: (value: string | number | null) => void;
}) {
  return <div><label>{label}<input type={type} min={type === "number" ? 0 : undefined} step={type === "number" ? 1 : undefined}
    value={value ?? ""} onChange={e => onChange(e.target.value === "" ? null : type === "number" ? Number(e.target.value) : e.target.value)} /></label>
    {source.status !== "found" ? <span className="badge">{vi.confirm.missing}</span> : source.confidence != null && source.confidence < .8 && <span className="badge">{vi.confirm.low}</span>}
    {(source.evidence?.quote || source.raw_text) && <blockquote className="evidence">{source.evidence?.quote || source.raw_text}</blockquote>}
  </div>;
}
