import { vi } from "../../i18n/vi";

export type RepaymentDraft = { schedule?: { due?: string | null; amount: number }[] | null; rule?: unknown } | null;
export default function RepaymentEditor({ value, onChange }: { value: RepaymentDraft; onChange: (next: RepaymentDraft) => void }) {
  const schedule = value?.schedule ?? [];
  return <>{!schedule.length && <p className="notice">{vi.confirm.noAmount}</p>}
    {schedule.map((item, i) => <div className="schedule-row" key={i}>
      <label>{vi.confirm.due}<input type="date" value={item.due ?? ""} onChange={e => onChange({ schedule: schedule.map((v, j) => j === i ? { ...v, due: e.target.value || null } : v), rule: null })} /></label>
      <label>{vi.confirm.amount}<input type="number" min="0" step="1" value={item.amount} onChange={e => onChange({ schedule: schedule.map((v, j) => j === i ? { ...v, amount: Number(e.target.value) } : v), rule: null })} /></label>
      <button type="button" onClick={() => onChange({ schedule: schedule.filter((_, j) => i !== j), rule: null })}>{vi.confirm.remove}</button>
    </div>)}<button type="button" onClick={() => onChange({ schedule: [...schedule, { due: null, amount: 0 }], rule: null })}>{vi.confirm.add}</button></>;
}
