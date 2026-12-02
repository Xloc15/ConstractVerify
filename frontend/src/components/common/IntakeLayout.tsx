import type { ReactNode } from "react";
import AppShell from "./AppShell";
export default function IntakeLayout({ step, children }: { step: 1 | 2; children: ReactNode }) {
  return <AppShell step={step}>{children}</AppShell>;
}
