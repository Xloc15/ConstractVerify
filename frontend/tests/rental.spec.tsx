import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import ReportBody from "../src/components/report/ReportBody";
import ContractTypePicker from "../src/components/upload/ContractTypePicker";
import RentalConfirmScreen from "../src/screens/RentalConfirmScreen";

const api = vi.hoisted(() => ({ apiRequest: vi.fn() }));
vi.mock("../src/api/client", async original => ({ ...await original<object>(), ...api }));

const ev = (quote: string, page = 1) => ({ page, clause_id: "c1", quote, bbox: null });
const snapshot = {
  session_id: "s1", status: "ready", contract_type: "rental_housing", confirmed: null,
  page_urls: ["/api/sessions/s1/pages/1/image"], page_quality: [],
  field_specs: [
    { path: "monthly_rent", label: "Tiền thuê mỗi tháng", kind: "money", required: true },
    { path: "deposit", label: "Tiền đặt cọc", kind: "money", required: true },
    { path: "tenant_notice_days", label: "Bên thuê phải báo trước khi trả nhà (ngày)", kind: "count", required: false },
    { path: "rent_increase_terms", label: "Điều khoản điều chỉnh giá thuê", kind: "text", required: false },
  ],
  extraction: {
    extraction_id: "rx1", model: "m", prompt_version: "p", clauses: [],
    type_check: { detected: "loan", matches_choice: false, keywords: ["hợp đồng vay"] },
    fields: {
      monthly_rent: { value: 4000000, status: "found", evidence: ev("Giá thuê là 4.000.000 đồng/tháng.") },
      deposit: { value: 5000000, status: "ambiguous", evidence: ev("Đặt cọc 16.000.000 đồng."), note: "Giá trị chưa khớp câu trích; hãy đối chiếu bản gốc." },
      tenant_notice_days: { value: null, status: "not_stated", evidence: null },
      rent_increase_terms: { value: "Bên cho thuê được tăng giá bất cứ lúc nào.", status: "found", evidence: ev("Bên cho thuê được tăng giá bất cứ lúc nào.", 2) },
    },
  },
};

beforeEach(() => vi.clearAllMocks());

function mount() {
  return render(<MemoryRouter initialEntries={["/sessions/s1/confirm"]}><Routes>
    <Route path="/sessions/:sessionId/confirm" element={<RentalConfirmScreen sessionId="s1" />} />
    <Route path="/sessions/:sessionId/report" element={<p>Trang báo cáo</p>} />
  </Routes></MemoryRouter>);
}

it("contract type picker offers loan and rental, and says deposit-sale is not yet supported", () => {
  const onChange = vi.fn();
  render(<ContractTypePicker value="loan" onChange={onChange} />);
  fireEvent.click(screen.getByLabelText(/Hợp đồng thuê nhà ở/));
  expect(onChange).toHaveBeenCalledWith("rental_housing");
  expect(screen.getByText(/Đặt cọc mua nhà đất: sắp hỗ trợ/)).toBeInTheDocument();
});

it("rental confirm shows each value with its verbatim source, flags mismatches and type doubts", async () => {
  api.apiRequest.mockResolvedValue(snapshot);
  mount();
  expect(await screen.findByText("Giá thuê là 4.000.000 đồng/tháng.")).toBeInTheDocument();
  expect(screen.getByLabelText("Tiền thuê mỗi tháng")).toHaveValue("4.000.000");
  expect(screen.getByText("Cần đối chiếu lại")).toBeInTheDocument();
  expect(screen.getByText(/chưa khớp câu trích/)).toBeInTheDocument();
  expect(screen.getByText("Hợp đồng không ghi")).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("có vẻ là hợp đồng vay tiền");
  expect(screen.getByRole("button", { name: "Xác nhận và xem báo cáo" })).toBeDisabled();
});

it("user edits are sent only after confirming the comparison, then the report opens", async () => {
  api.apiRequest.mockImplementation(async (path: string, init?: RequestInit) =>
    init?.method === "POST" ? { ...snapshot, status: "confirmed" } : snapshot);
  mount();
  const deposit = await screen.findByLabelText("Tiền đặt cọc");
  fireEvent.change(deposit, { target: { value: "16.000.000" } });
  expect(screen.getByText("Bạn đã sửa")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: "Xác nhận và xem báo cáo" }));
  // Lớp phủ "đang xử lý" hiện trước, báo thành công rồi tự chuyển sang Kết quả.
  expect(await screen.findByRole("dialog", { name: /Đang xử lý hợp đồng|Đã xác nhận dữ liệu/ })).toBeInTheDocument();
  expect(await screen.findByText("Trang báo cáo", {}, { timeout: 6000 })).toBeInTheDocument();
  const post = api.apiRequest.mock.calls.find(([, i]) => i?.method === "POST")!;
  expect(post[0]).toBe("/sessions/s1/rental/confirm");
  const body = JSON.parse(post[1].body);
  expect(body.reviewed).toBe(true);
  expect(body.values.deposit).toBe(16000000);
  expect(body.values.monthly_rent).toBe(4000000);
});

it("rent is required before confirming", async () => {
  api.apiRequest.mockResolvedValue(snapshot);
  mount();
  fireEvent.change(await screen.findByLabelText("Tiền thuê mỗi tháng"), { target: { value: "" } });
  fireEvent.click(screen.getByRole("checkbox"));
  await waitFor(() => expect(screen.getByText("Hãy nhập tiền thuê mỗi tháng.")).toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Xác nhận và xem báo cáo" })).toBeDisabled();
});

it("rental report shows rent, deposit in months, upfront money and landlord questions", () => {
  const report = {
    contract_type: "rental_housing", input_hash: "rental:x", verdict: "caution", verdict_reason_code: "RENTAL_FINDINGS",
    headline: "Hợp đồng thuê nhà có 1 điểm nên làm rõ.", disclaimer: "Tham khảo.",
    branch_status: { rule_engine: "ok", clause_analysis: "ok" }, numbers: null, breakdown: null,
    rental: { monthly_rent: 4000000, deposit: 16000000, deposit_months: "4.0", term_months: 12, payment_cycle_months: 3,
      upfront_total: 28000000, start_date: "2027-01-01", end_date: "2028-01-01", tenant_notice_days: 60, landlord_notice_days: 15, deposit_refund_days: null },
    findings: [], questions_for_lender: ["Có thể giảm tiền cọc không?"], glossary: [],
  } as never;
  render(<MemoryRouter><ReportBody report={report} /></MemoryRouter>);
  expect(screen.getByText("Bằng 4 tháng tiền thuê")).toBeInTheDocument();
  expect(screen.getByText("28.000.000 đ")).toBeInTheDocument();
  expect(screen.getByText("Từ 01/01/2027 đến 01/01/2028")).toBeInTheDocument();
  expect(screen.getByText("Câu hỏi dành cho bên cho thuê")).toBeInTheDocument();
  expect(screen.queryByText("Tiền thực nhận")).toBeNull();
});
