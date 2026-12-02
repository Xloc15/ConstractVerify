import { Building2, HandCoins, Home } from "lucide-react";

export type ContractType = "loan" | "rental_housing";

const OPTIONS: { value: ContractType; label: string; hint: string; Icon: typeof Home }[] = [
  { value: "loan", label: "Hợp đồng vay tiền", hint: "Vay cá nhân, cầm đồ, app vay", Icon: HandCoins },
  { value: "rental_housing", label: "Hợp đồng thuê nhà ở", hint: "Phòng trọ, căn hộ, nhà nguyên căn", Icon: Home },
];

// Loại hợp đồng quyết định bộ trường cần đọc và bộ luật dùng để rà soát (ADR 0005).
export default function ContractTypePicker({ value, onChange }: { value: ContractType; onChange: (next: ContractType) => void }) {
  return <fieldset className="lender-cards contract-type-cards"><legend>Loại hợp đồng</legend>
    {OPTIONS.map(({ value: v, label, hint, Icon }) => <label key={v} className={value === v ? "radio-card selected" : "radio-card"}>
      <input type="radio" name="contract-type" checked={value === v} onChange={() => onChange(v)} />
      <Icon size={20} strokeWidth={1.5} aria-hidden="true" />
      <span>{label}<small>{hint}</small></span>
    </label>)}
    <p className="muted contract-type-soon"><Building2 size={14} aria-hidden="true" /> Đặt cọc mua nhà đất: sắp hỗ trợ.</p>
  </fieldset>;
}
