import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import "./intake.css";

export default function IntakeLayout({ step, children }: { step: 1 | 2; children: ReactNode }) {
  return <main className="intake"><header><Link to="/scan" className="brand">ConstractVerify</Link>
    <p>{vi.scan.subtitle}</p></header>
    <nav aria-label={vi.scan.steps} className="steps"><span aria-current={step === 1 ? "step" : undefined}>1. {vi.scan.title}</span>
      <span aria-current={step === 2 ? "step" : undefined}>2. {vi.confirm.title}</span><span>3. {vi.confirm.report}</span></nav>
    {children}<footer>{vi.scan.disclaimer}</footer></main>;
}
