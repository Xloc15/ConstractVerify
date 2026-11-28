import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { vi as text } from "../src/i18n/vi";
import ScanScreen from "../src/screens/ScanScreen";
import ConfirmScreen from "../src/screens/ConfirmScreen";
import { ApiError } from "../src/api/client";
import raw from "../../backend/tests/fixtures/cases/case01_clean/extraction.json";

const api = vi.hoisted(() => ({ scan: vi.fn(), snapshot: vi.fn(), confirm: vi.fn() }));
vi.mock("../src/api/intake", () => api);

beforeEach(() => { vi.clearAllMocks(); URL.createObjectURL = vi.fn(() => "blob:test"); URL.revokeObjectURL = vi.fn(); });

function confirmation() {
  const empty = { value: null, status: "not_stated", raw_text: null, confidence: null, evidence: null };
  const extraction = { ...raw, fields: { ...raw.fields, term: empty } };
  api.snapshot.mockResolvedValue({ session_id: "s1", status: "ready", extraction,
    classification: { scope: "in_scope", lender_kind_user: "individual", lender_kind: "individual" }, confirmed: null });
  render(<MemoryRouter initialEntries={["/sessions/s1/confirm"]}><Routes><Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen />} /></Routes></MemoryRouter>);
}

describe("Scan", () => {
  it("requires files and consent before sending", () => {
    render(<MemoryRouter><ScanScreen /></MemoryRouter>);
    expect(screen.getByRole("button", { name: text.scan.start })).toBeDisabled();
    fireEvent.change(screen.getByLabelText(text.scan.choose), { target: { files: [new File(["fake"], "test.png", { type: "image/png" })] } });
    expect(screen.getByRole("button", { name: text.scan.start })).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox"));
    expect(screen.getByRole("button", { name: text.scan.start })).toBeEnabled();
  });
  it("shows the missing pipeline error without fake success", async () => {
    api.scan.mockRejectedValue(new ApiError("INTAKE_PIPELINE_UNAVAILABLE", "Chưa có pipeline"));
    render(<MemoryRouter><ScanScreen /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText(text.scan.choose), { target: { files: [new File(["fake"], "test.png")] } });
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: text.scan.start }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Chưa có pipeline");
  });
});

describe("Confirm", () => {
  it("does not submit until user confirms, sends edited values", async () => {
    confirmation();
    await screen.findByText(text.confirm.heading);
    expect(screen.getByRole("button", { name: text.confirm.submit })).toBeDisabled();
    fireEvent.change(screen.getByLabelText(text.confirm.received), { target: { value: "8000000" } });
    fireEvent.click(screen.getByRole("checkbox"));
    api.confirm.mockRejectedValue(new ApiError("TEST", "Kiểm thử"));
    fireEvent.click(screen.getByRole("button", { name: text.confirm.submit }));
    await waitFor(() => expect(api.confirm).toHaveBeenCalled());
    expect(api.confirm.mock.calls[0][1].field_overrides["fields.amount_received"]).toBe(8000000);
    expect(api.confirm.mock.calls[0][1].extraction_id).toBe("case01_clean");
  });
  it("shows derived values and only resubmits after explicit acceptance", async () => {
    confirmation(); await screen.findByText(text.confirm.heading);
    api.confirm.mockRejectedValueOnce(new ApiError("CONFIRM_DERIVED_REQUIRED", "Xác nhận suy ra", { fields: ["fields.amount_received"], amount_received: 8000000, repayment_schedule: [] }));
    fireEvent.click(screen.getByRole("checkbox")); fireEvent.click(screen.getByRole("button", { name: text.confirm.submit }));
    await screen.findByText(text.confirm.seeDerived);
    expect(api.confirm).toHaveBeenCalledTimes(1);
    api.confirm.mockRejectedValueOnce(new ApiError("TEST", "Kết thúc kiểm thử"));
    fireEvent.click(screen.getByRole("button", { name: text.confirm.acceptDerived }));
    await waitFor(() => expect(api.confirm).toHaveBeenCalledTimes(2));
    expect(api.confirm.mock.calls[1][1].confirmed_derived).toEqual(["fields.amount_received"]);
  });
});
