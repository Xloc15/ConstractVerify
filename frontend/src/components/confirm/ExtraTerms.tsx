import DraftEditor from "../common/DraftEditor";
import { Select } from "./MoneyItemEditor";
import { vi } from "../../i18n/vi";

type Terms = Record<string, unknown> | null;
function ExtraTermsForm({ term, prepayment, change }: { term: Terms; prepayment: Terms; change: (name: string, value: Terms) => void }) {
  const pre = (key: string, value: unknown) => change("prepayment", { allowed: "unclear", fee_kind: "unknown", ...prepayment, [key]: value });
  return <>
    <details><summary>{vi.confirm.term}</summary><div className="grid">
      <label>{vi.confirm.occurrences}<input type="number" min="1" step="1" value={String(term?.count ?? "")} onChange={e => change("term", { ...term, count: e.target.value ? Number(e.target.value) : null, unit: term?.unit ?? "month" })} /></label>
      <Select label={vi.confirm.frequency} value={term?.unit as string} options={vi.confirm.periods} onChange={unit => change("term", { ...term, unit })} />
      <label>{vi.confirm.maturity}<input type="date" value={String(term?.end_date ?? "")} onChange={e => change("term", { ...term, end_date: e.target.value || null })} /></label>
      <button type="button" onClick={() => change("term", null)}>{vi.confirm.missing}</button>
    </div></details>
    <details><summary>{vi.confirm.prepayment}</summary><div className="grid">
      <Select label={vi.confirm.allowedPrepayment} value={prepayment?.allowed as string} options={vi.confirm.tri} onChange={v => pre("allowed", v)} />
      <Select label={vi.confirm.feeKind} value={prepayment?.fee_kind as string} options={{ unknown: "Chưa xác định", none: vi.confirm.noFee, rate: vi.confirm.interestKinds.rate, fixed_amount: vi.confirm.amount }} onChange={v => pre("fee_kind", v)} />
      {prepayment?.fee_kind === "rate" && <label>{vi.confirm.rate}<input inputMode="decimal" value={prepayment.fee_rate == null ? "" : String(Number(prepayment.fee_rate) * 100)} onChange={e => pre("fee_rate", e.target.value === "" ? null : String(Number(e.target.value.replace(",", ".")) / 100))} /></label>}
      {prepayment?.fee_kind === "fixed_amount" && <label>{vi.confirm.amount}<input type="number" min="0" step="1" value={String(prepayment.fee_amount ?? "")} onChange={e => pre("fee_amount", e.target.value ? Number(e.target.value) : null)} /></label>}
      <Select label={vi.confirm.base} value={prepayment?.base as string} options={vi.confirm.bases} onChange={v => pre("base", v)} />
      <label>{vi.confirm.noticeDays}<input type="number" min="0" step="1" value={String(prepayment?.notice_days ?? "")} onChange={e => pre("notice_days", e.target.value ? Number(e.target.value) : null)} /></label>
      <button type="button" onClick={() => change("prepayment", null)}>{vi.confirm.missing}</button>
    </div></details>
  </>;
}

export default function ExtraTerms({ term, prepayment, change, onEditing, onSaveAll }: { term: Terms; prepayment: Terms; change: (name: string, value: Terms) => void; onEditing?: (active: boolean) => void; onSaveAll?: (value: {term: Terms; prepayment: Terms}) => void }) {
  return <DraftEditor label={`${vi.confirm.term} / ${vi.confirm.prepayment}`} value={{term, prepayment}} onEditing={onEditing} onSave={v => { if (onSaveAll) onSaveAll(v); else { change("term", v.term); change("prepayment", v.prepayment); } }}>{(draft, setDraft) => <ExtraTermsForm {...draft} change={(name, value) => setDraft({...draft, [name]:value})} />}</DraftEditor>;
}
