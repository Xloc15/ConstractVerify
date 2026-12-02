import { prepareUpload, type PreparedUpload } from "../upload/prepare";
import type { components } from "./types.gen";
import { ApiError, apiGet, apiPost, apiRequest } from "./client";

export type ConfirmView = components["schemas"]["ConfirmView"];
const completeDecisions = (edits: Edits): Edits => ({...edits, unaccounted_decisions: (edits.unaccounted_decisions ?? []).filter(d=>d.action !== "part_of_field" || !!d.field)});
export const saveDraft = (id: string, edits: Edits, revision: number) => apiRequest<Snapshot>(`/sessions/${encodeURIComponent(id)}/confirm/draft`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ edits: completeDecisions(edits), revision }) });
export const review = (id: string, edits: Edits) => apiPost<ConfirmView>(`/sessions/${encodeURIComponent(id)}/confirm/review`, completeDecisions(edits));

export type Snapshot = components["schemas"]["IntakeSnapshot"];
export type Extraction = NonNullable<Snapshot["extraction"]>;
export type Edits = components["schemas"]["ConfirmEdits-Input"];
export type LenderKind = components["schemas"]["LenderKind"];
export type MoneyItem = NonNullable<Extraction["money_items"]>[number];
export type MoneyDecision = NonNullable<Edits["money_item_decisions"]>[number];

export const snapshot = (id: string) => apiGet<Snapshot>(`/sessions/${encodeURIComponent(id)}/extraction`);
export const confirm = (id: string, edits: Edits) => apiPost<Snapshot>(`/sessions/${encodeURIComponent(id)}/confirm`, edits);

export type ContractType = "loan" | "rental_housing";

export async function scan(files: File[], lender: LenderKind, signal: AbortSignal, onPages?: (snapshot: Snapshot) => void, onPrepared?: (result: PreparedUpload) => void, contractType: ContractType = "loan") {
  // Session lifecycle belongs to Lộc; API contract documented in HUNG_HANDOFF.md.
  let mode = "fixture";
  try { mode = (await apiRequest<{ extraction_mode: string }>("/config", { signal })).extraction_mode; }
  catch (error) { if (signal.aborted) throw error; } // fallback: preserve originals, backend still normalizes
  const prepared = await prepareUpload(files, mode, signal);
  onPrepared?.(prepared);
  if (signal.aborted) throw new DOMException("Aborted", "AbortError");
  const session = await apiPost<{ session_id: string }>("/sessions", {}, signal);
  const form = new FormData();
  prepared.files.forEach(file => form.append("files", file));
  form.append("order", JSON.stringify(files.map((_, i) => i)));
  const uploaded = await apiRequest<Snapshot>(`/sessions/${session.session_id}/pages`, { method: "POST", body: form, signal });
  onPages?.(uploaded);
  return apiPost<Snapshot>(`/sessions/${session.session_id}/extraction`, { lender_kind: lender, contract_type: contractType }, signal);
}


// Retry the existing upload; never silently create a second session or re-upload photos.
export async function retryExtraction(id: string, lender: LenderKind, signal: AbortSignal, contractType: ContractType = "loan") {
  const path = `/sessions/${encodeURIComponent(id)}/extraction`;
  const current = await apiRequest<Snapshot>(path, { signal });
  if (current.status === "extracting") throw new ApiError("EXTRACTION_IN_PROGRESS", "Hợp đồng vẫn đang được đọc. Hãy chờ rồi thử lại.");
  const sameType = (current.contract_type ?? "loan") === contractType;
  if (sameType && contractType === "rental_housing" && current.status === "ready") return current;
  if (sameType && current.extraction && current.classification?.lender_kind_user === lender) return current;
  return apiPost<Snapshot>(path, { lender_kind: lender, contract_type: contractType }, signal);
}
