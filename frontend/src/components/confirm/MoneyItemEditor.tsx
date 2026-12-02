import DraftEditor from "../common/DraftEditor";
import { useState } from "react";
import type { MoneyDecision, MoneyItem } from "../../api/intake";
import { vi } from "../../i18n/vi";

export function Select({ label, value, options, onChange }: { label: string; value?: string | null; options: Record<string, string>; onChange: (value: string) => void }) {
  return <label>{label}<select value={value ?? ""} onChange={e => onChange(e.target.value)}>
    {value && !(value in options) && <option value={value}>Chưa rõ — cần chọn lại</option>}<option value="" disabled>{vi.confirm.choose}</option>{Object.entries(options).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
  </select></label>;
}

export function decisionFor(item: MoneyItem): MoneyDecision {
  return { id: item.id, amount_kind:item.amount_kind, percent:item.percent, percent_base:item.percent_base, payer: item.payer, payee: item.payee, mandatory: item.mandatory,
    payee_designated_by_lender: item.payee_designated_by_lender ?? null, refundable: item.refundable,
    deducted_from_disbursement: item.deducted_from_disbursement, timing: item.timing,
    frequency: item.frequency ?? null, amount: item.amount_kind === "percent_of_base" ? null : item.amount ?? null, occurrences: item.occurrences ?? null };
}

function MoneyItemForm({ item, value, onChange, onConfirm, confirmed }: { item: MoneyItem; value: MoneyDecision; onChange: (value: MoneyDecision) => void; onConfirm?: () => void; confirmed?: boolean }) {
  const set = (key: keyof MoneyDecision, next: unknown) => onChange({ ...value, [key]: next });
  return <article className="money-card"><h3>{item.label_in_contract}</h3><blockquote className="evidence">{item.evidence.quote ?? item.raw_text}</blockquote>
    {item.amount_kind === "percent_of_base" && <p className="notice">{vi.confirm.rate}: {item.percent} — {vi.confirm.bases[item.percent_base ?? "unknown"]}. {vi.confirm.derived}</p>}
    <p className="muted">Ô trống của khoản đã trích xuất giữ dữ liệu nguồn; nhập 0 chỉ khi hợp đồng quy định không thu. Phí theo tỷ lệ được code quy đổi thành tiền.</p><div className="grid">
      <Select label="Cách xác định khoản thu" value={value.amount_kind ?? item.amount_kind} options={{fixed:"Số tiền cố định",percent_of_base:"Tỷ lệ trên cơ sở tính"}} onChange={v=>onChange({...value,amount_kind:v as MoneyDecision["amount_kind"],amount:null})}/>
      {(value.amount_kind ?? item.amount_kind) === "percent_of_base" ? <><label>Tỷ lệ phí (%)<input inputMode="decimal" value={value.percent == null ? "" : String(Number(value.percent)*100)} onChange={e=>set("percent",e.target.value===""?null:String(Number(e.target.value.replace(",","."))/100))}/></label><Select label="Cơ sở tính phí" value={value.percent_base} options={{principal_stated:"Gốc ghi giấy",amount_received:"Tiền thực nhận"}} onChange={v=>set("percent_base",v)}/></> : <label>{vi.confirm.amount}<input type="number" min="0" step="1" value={value.amount ?? ""} onChange={e => set("amount", e.target.value ? Number(e.target.value) : null)} /></label>}
      <Select label={vi.confirm.payer} value={value.payer} options={Object.fromEntries(Object.entries(vi.confirm.parties).filter(([key]) => key !== "unknown"))} onChange={v => set("payer", v)} />
      <Select label={vi.confirm.payee} value={value.payee} options={Object.fromEntries(Object.entries(vi.confirm.parties).filter(([key]) => key === "lender" || key === "third_party"))} onChange={v => set("payee", v)} />
      <Select label={vi.confirm.refundable} value={value.refundable} options={vi.confirm.tri} onChange={v => set("refundable", v)} />
      <Select label={vi.confirm.mandatory} value={value.mandatory} options={vi.confirm.tri} onChange={v => set("mandatory", v)} />
      {value.payee === "third_party" && <Select label={vi.confirm.designated} value={value.payee_designated_by_lender} options={vi.confirm.tri} onChange={v => set("payee_designated_by_lender", v)} />}
      <Select label={vi.confirm.deducted} value={value.deducted_from_disbursement} options={vi.confirm.tri} onChange={v => set("deducted_from_disbursement", v)} />
      <Select label={vi.confirm.when} value={value.timing} options={vi.confirm.timing} onChange={v => set("timing", v)} />
      {value.timing === "periodic" && <><Select label={vi.confirm.frequency} value={value.frequency} options={vi.confirm.periods} onChange={v => set("frequency", v)} />
        <label>{vi.confirm.occurrences}<input type="number" min="1" step="1" value={value.occurrences ?? ""} onChange={e => set("occurrences", e.target.value ? Number(e.target.value) : null)} /></label></>}
    </div>{onConfirm && <button type="button" disabled={confirmed} onClick={onConfirm}>{confirmed ? "Đã xác nhận khoản tiền" : "Đúng, tôi đã kiểm tra khoản tiền"}</button>}</article>;
}

/** `done`: máy chủ đã coi khoản này là đủ (xanh). `missing`: dữ kiện còn thiếu dù đã bấm Đúng. */
export default function MoneyItemEditor({ item, value, onChange, onConfirm, confirmed, done = confirmed, missing = [], onEditing }: { item: MoneyItem; value: MoneyDecision; onChange: (value: MoneyDecision) => void; onConfirm?: () => void; confirmed?: boolean; done?: boolean; missing?: string[]; onEditing?: (active: boolean) => void }) {
  const [editing, setEditing] = useState(false);
  return <article className={`money-card ${done ? "is-confirmed" : "is-pending"}`}><blockquote>{item.evidence.quote ?? item.raw_text}</blockquote>
    <DraftEditor label={item.label_in_contract} value={value} onSave={onChange} onEditing={active => { setEditing(active); onEditing?.(active); }}
      extraAction={<button type="button" className="confirm-btn" disabled={confirmed || editing} onClick={onConfirm}>{confirmed ? "Đã xác nhận" : "Đúng"}</button>}>{(draft, setDraft) => <MoneyItemForm item={item} value={draft} onChange={setDraft} />}</DraftEditor>
    {confirmed && !done && !!missing.length && <p className="money-missing" role="status">Còn thiếu: {missing.join(", ")}. Bấm Sửa để chọn.</p>}</article>;
}
