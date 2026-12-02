import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import "./intake-workspace.css";

export function Stepper({ step }: { step: number }) {
  return <nav aria-label={vi.common.stepsLabel}><ol className="steps">{vi.common.steps.map((label, i) => <li key={label} aria-current={step === i + 1 ? "step" : undefined}><span className="step-number">{i < step - 1 ? "✓" : i + 1}</span>{label}</li>)}</ol></nav>;
}
export default function AppShell({ step, children }: { step: number; children: ReactNode }) {
  return <div className="intake"><header className="app-header"><Link to="/" className="brand">{vi.common.brand}</Link></header><Stepper step={step} /><main>{children}</main><footer>{vi.common.disclaimer}</footer></div>;
}
