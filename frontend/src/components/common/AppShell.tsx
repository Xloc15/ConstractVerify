import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import "./intake-workspace.css";
import "./workspace-refresh.css";
import { FileCheck2 } from "lucide-react";
import AccountMenu from "./AccountMenu";

export function Stepper({ step }: { step: number }) {
  return <nav aria-label={vi.common.stepsLabel}><ol className="steps">{vi.common.steps.map((label, i) => <li key={label} aria-current={step === i + 1 ? "step" : undefined}><span className="step-number">{i < step - 1 ? "✓" : i + 1}</span>{label}</li>)}</ol></nav>;
}
export default function AppShell({ step, children }: { step: number; children: ReactNode }) {
  return <div className="intake"><a className="skip-link" href="#workspace-main">{vi.common.skip}</a><header className="app-header"><Link to="/" className="brand"><FileCheck2 size={25} strokeWidth={1.5} aria-hidden="true" />{vi.common.brand}</Link><span className="header-caption">Đọc rõ trước khi ký</span><AccountMenu /></header>{step > 0 && <Stepper step={step} />}<main id="workspace-main" tabIndex={-1}>{children}</main><footer>{vi.common.disclaimer}</footer></div>;
}
