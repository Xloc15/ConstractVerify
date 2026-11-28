import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import "./intake.css";

export default function IntakeLayout({ step, children }: { step: 1 | 2; children: ReactNode }) {
  return <main className="intake"><header><Link to="/" className="brand">{vi.common.brand}</Link></header>
    <nav aria-label={vi.common.stepsLabel} className="steps">{vi.common.steps.map((label, i) =>
      <span key={label} aria-current={step === i + 1 ? "step" : undefined}>{i + 1}. {label}</span>)}</nav>
    {children}<footer>{vi.common.disclaimer}</footer></main>;
}
