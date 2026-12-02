import DraftEditor from "../common/DraftEditor";
import { Select } from "./MoneyItemEditor";
import { vi } from "../../i18n/vi";

function TermsForm({ value, onChange, penalty = false }: {
  value: Record<string, unknown> | null; onChange: (v: Record<string, unknown> | null) => void; penalty?: boolean;
}) {
  function set(key: string, next: unknown) { onChange({ ...value, [key]: next }); }
  const kind = typeof value?.kind === "string" ? value.kind : "";
  const kinds = penalty ? { rate: vi.confirm.interestKinds.rate, fixed_amount: vi.confirm.amount } : vi.confirm.interestKinds;
  return <div className="grid"><Select label={vi.confirm.interest} value={kind} options={kinds}
    onChange={v => onChange(penalty ? { kind: v, base: "unknown" } : { kind: v, base: "unknown", method: "unknown" })} />
    <button type="button" onClick={() => onChange(null)}>{vi.confirm.missing}</button>
    {kind === "rate" && <label>{vi.confirm.rate}<input inputMode="decimal" value={String(value?.rate ?? "")} onChange={e => set("rate", e.target.value)} /></label>}
    {["amount_per_unit", "fixed_amount"].includes(kind) && <label>{vi.confirm.amount}<input type="number" min="0" step="1" value={String(value?.amount ?? "")} onChange={e => set("amount", e.target.value ? Number(e.target.value) : null)} /></label>}
    {kind === "amount_per_unit" && <label>{vi.confirm.perPrincipal}<input type="number" min="1" step="1" value={String(value?.per_principal ?? "")} onChange={e => set("per_principal", e.target.value ? Number(e.target.value) : null)} /></label>}
    {kind === "lump_sum" && <label>{vi.confirm.totalInterest}<input type="number" min="0" step="1" value={String(value?.total_amount ?? "")} onChange={e => set("total_amount", e.target.value ? Number(e.target.value) : null)} /></label>}
    {["rate", "amount_per_unit"].includes(kind) && <><Select label={vi.confirm.frequency} value={value?.period as string} options={vi.confirm.periods} onChange={v => set("period", v)} />
      <Select label={vi.confirm.base} value={value?.base as string} options={vi.confirm.bases} onChange={v => set("base", v)} /></>}
    {!penalty && kind && kind !== "none" && <Select label={vi.confirm.method} value={value?.method as string} options={vi.confirm.methods} onChange={v => set("method", v)} />}
  </div>;
}

export default function TermsEditor({ value, onChange, penalty = false, onEditing }: {
  value: Record<string, unknown> | null; onChange: (v: Record<string, unknown> | null) => void; penalty?: boolean; onEditing?: (active: boolean) => void;
}) {
  return <DraftEditor label={penalty ? vi.confirm.penalty : vi.confirm.interest} value={value} onSave={onChange} onEditing={onEditing}>{(draft, setDraft) => <TermsForm value={draft} onChange={setDraft} penalty={penalty} />}</DraftEditor>;
}
