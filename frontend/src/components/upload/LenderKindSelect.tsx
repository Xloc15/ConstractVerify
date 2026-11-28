import type { LenderKind } from "../../api/intake";
import { vi } from "../../i18n/vi";

// value = null: chưa chọn; không chọn sẵn để người dùng phải chọn một lần (Design.md §15.2 #8).
export default function LenderKindSelect({ value, onChange }: { value: LenderKind | null; onChange: (v: LenderKind) => void }) {
  return <label>{vi.upload.lender}<select value={value ?? ""} required onChange={e => onChange(e.target.value as LenderKind)}>
    {value === null && <option value="" disabled>{vi.upload.chooseLender}</option>}
    {Object.entries(vi.upload.lenders).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
  </select></label>;
}
