import type { components } from "./types.gen";
import { apiGet, apiPost, apiRequest } from "./client";

export type Snapshot = components["schemas"]["IntakeSnapshot"];
export type Extraction = NonNullable<Snapshot["extraction"]>;
export type Edits = components["schemas"]["ConfirmEdits"];
export type LenderKind = components["schemas"]["LenderKind"];
export type MoneyItem = NonNullable<Extraction["money_items"]>[number];
export type MoneyDecision = NonNullable<Edits["money_item_decisions"]>[number];

export const snapshot = (id: string) => apiGet<Snapshot>(`/sessions/${encodeURIComponent(id)}/extraction`);
export const confirm = (id: string, edits: Edits) => apiPost<Snapshot>(`/sessions/${encodeURIComponent(id)}/confirm`, edits);

export async function scan(files: File[], lender: LenderKind, signal: AbortSignal, onPages?: (snapshot: Snapshot) => void) {
  // Session lifecycle belongs to Lộc; API contract documented in HUNG_HANDOFF.md.
  const session = await apiPost<{ session_id: string }>("/sessions", {}, signal);
  const form = new FormData();
  files.forEach(file => form.append("files", file));
  form.append("order", JSON.stringify(files.map((_, i) => i)));
  const uploaded = await apiRequest<Snapshot>(`/sessions/${session.session_id}/pages`, { method: "POST", body: form, signal });
  onPages?.(uploaded);
  return apiPost<Snapshot>(`/sessions/${session.session_id}/extraction`, { lender_kind: lender }, signal);
}
