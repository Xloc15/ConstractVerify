import type { LenderKind } from "../../api/intake";
import { vi } from "../../i18n/vi";

export default function LenderKindSelect({ value, onChange }: { value: LenderKind; onChange: (v: LenderKind) => void }) {
  return <label>{vi.scan.lender}<select value={value} onChange={e => onChange(e.target.value as LenderKind)}>
    {Object.entries(vi.scan.lenders).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
  </select></label>;
}
