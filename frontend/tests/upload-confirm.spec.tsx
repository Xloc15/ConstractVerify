import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { vi as text } from "../src/i18n/vi";
import UploadScreen from "../src/screens/UploadScreen";
import HomeScreen from "../src/screens/HomeScreen";
import App from "../src/App";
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

const png = (name = "test.png") => new File(["fake"], name, { type: "image/png" });
const chooseLender = () => fireEvent.change(screen.getByLabelText(text.upload.lender), { target: { value: "individual" } });

describe("Upload", () => {
  it("requires files, lender and consent before sending, with the reason shown", () => {
    render(<MemoryRouter><UploadScreen /></MemoryRouter>);
    const start = () => screen.getByRole("button", { name: text.upload.start });
    expect(start()).toBeDisabled();
    expect(screen.getByText(text.upload.needFile)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(text.upload.choose), { target: { files: [png()] } });
    expect(screen.getByText(text.upload.needLender)).toBeInTheDocument();
    chooseLender();
    expect(screen.getByText(text.upload.needConsent)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox"));
    expect(start()).toBeEnabled();
  });
  it("has no camera capture input", () => {
    const { container } = render(<MemoryRouter><UploadScreen /></MemoryRouter>);
    expect(container.querySelector("input[capture]")).toBeNull();
    expect(container.querySelectorAll("input[type=file]")).toHaveLength(1);
  });
  it("rejects Word files with a save-as-PDF hint and keeps valid ones", () => {
    render(<MemoryRouter><UploadScreen /></MemoryRouter>);
    const docx = new File(["x"], "hop-dong.docx", { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" });
    fireEvent.change(screen.getByLabelText(text.upload.choose), { target: { files: [docx, png("trang1.png")] } });
    expect(screen.getByRole("alert")).toHaveTextContent(text.upload.wordNotSupported("hop-dong.docx"));
    expect(screen.getByText(/trang1\.png/)).toBeInTheDocument();
    expect(screen.queryByText(/^\d+\. hop-dong\.docx$/)).toBeNull();
  });
  it("accepts dropped files", () => {
    const { container } = render(<MemoryRouter><UploadScreen /></MemoryRouter>);
    fireEvent.drop(container.querySelector("section")!, { dataTransfer: { files: [png("keo-tha.png")] } });
    expect(screen.getByText(/keo-tha\.png/)).toBeInTheDocument();
  });
  it("shows the missing pipeline error without fake success", async () => {
    api.scan.mockRejectedValue(new ApiError("INTAKE_PIPELINE_UNAVAILABLE", "Chưa có pipeline"));
    render(<MemoryRouter><UploadScreen /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText(text.upload.choose), { target: { files: [png()] } });
    chooseLender();
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: text.upload.start }));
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

describe("Home and routes", () => {
  it("renders the home page with one visible primary action", () => {
    render(<MemoryRouter><HomeScreen /></MemoryRouter>);
    expect(screen.getByRole("heading", { level: 1, name: text.home.title })).toBeInTheDocument();
    const starts = screen.getAllByRole("link", { name: text.home.start });
    // Hero + cuối trang; nút trên header ẩn khỏi cây trợ năng khi hero còn trong màn (§1.5).
    expect(starts.every(a => a.getAttribute("href") === "/upload")).toBe(true);
  });
  it("redirects the old /scan route to /upload", () => {
    render(<MemoryRouter initialEntries={["/scan"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: text.upload.heading })).toBeInTheDocument();
  });
});
