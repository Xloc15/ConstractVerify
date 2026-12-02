import type { components } from "./types.gen";
import { apiRequest } from "./client";

export type RentalSnapshot = components["schemas"]["RentalSnapshot"];
export type RentalExtraction = NonNullable<RentalSnapshot["extraction"]>;
export type RentalFieldSpec = components["schemas"]["RentalFieldSpec"];
export type RentalFieldValue = components["schemas"]["RentalFieldValue"];
export type RentalValue = number | string | null;

const base = (id: string) => `/sessions/${encodeURIComponent(id)}/rental`;

export const rentalSnapshot = (id: string, signal?: AbortSignal) => apiRequest<RentalSnapshot>(base(id), { signal });
export const confirmRental = (id: string, values: Record<string, RentalValue>, basedOn: number | null) =>
  apiRequest<RentalSnapshot>(`${base(id)}/confirm`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ values, reviewed: true, based_on_version: basedOn }),
  });
