import type { LenderKind } from "../../api/intake";
import { vi } from "../../i18n/vi";

export default function LenderTypePicker({ value, onChange }: { value: LenderKind | null; onChange: (next: LenderKind) => void }) {
  return <fieldset className="lender-cards"><legend>{vi.upload.lender}</legend>{Object.entries(vi.upload.lenders).map(([key, label]) => <label className={value === key ? "radio-card selected" : "radio-card"} key={key}>
    <input type="radio" name="lender" checked={value === key} onChange={() => onChange(key as LenderKind)} /><span>{label}</span>
  </label>)}</fieldset>;
}
