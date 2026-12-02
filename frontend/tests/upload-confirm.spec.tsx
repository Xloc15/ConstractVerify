import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { vi as text } from "../src/i18n/vi";
import UploadScreen from "../src/screens/UploadScreen";
import HomeScreen from "../src/screens/HomeScreen";
import App from "../src/App";
import ConfirmScreen from "../src/screens/ConfirmScreen";
import { ApiError } from "../src/api/client";
import raw from "../../backend/tests/fixtures/cases/case01_clean/extraction.json";

const api = vi.hoisted(() => ({ retryExtraction: vi.fn(), scan: vi.fn(), snapshot: vi.fn(), review: vi.fn(), confirm: vi.fn() }));
vi.mock("../src/api/intake", () => api);

beforeEach(() => { vi.clearAllMocks(); URL.createObjectURL = vi.fn(() => "blob:test"); URL.revokeObjectURL = vi.fn(); });

function confirmation(recovery_issues: {field:string; issue_codes:string[]; page:number}[] = []) {
  api.review.mockImplementation(async (_id, edits) => {
    const paths = ["principal_stated", "amount_received", "disbursement_date", "interest", "repayment"].map(n => `fields.${n}`);
    const pending = paths.filter(p => !edits.confirmed_fields?.includes(p));
    return { extraction_id: "case01_clean", pending_count: pending.length, pending, confidence_threshold: .8,
      fields: paths.map(path => ({ path, value: 1, status: "found", confirmed: !pending.includes(path) })) };
  });
  const empty = { value: null, status: "not_stated", raw_text: null, confidence: null, evidence: null };
  const extraction = { ...raw, recovery_issues, fields: { ...raw.fields, term: empty } };
  api.snapshot.mockResolvedValue({ session_id: "s1", status: "ready", extraction,
    classification: { scope: "in_scope", lender_kind_user: "individual", lender_kind: "individual" }, confirmed: null });
  render(<MemoryRouter initialEntries={["/sessions/s1/confirm"]}><Routes><Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen />} /></Routes></MemoryRouter>);
}

const png = (name = "test.png") => new File(["fake"], name, { type: "image/png" });
const chooseLender = () => fireEvent.click(screen.getByRole("radio", { name: text.upload.lenders.individual }));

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
  it("accepts ten images and rejects an eleventh", () => {
    render(<MemoryRouter><UploadScreen /></MemoryRouter>);
    const files = Array.from({ length: 10 }, (_, i) => png(`limit-${i + 1}.png`));
    fireEvent.change(screen.getByLabelText(text.upload.choose), { target: { files } });
    expect(screen.getByText(/10\. limit-10\.png/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(text.upload.choose), { target: { files: [png("limit-11.png")] } });
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.queryByText(/11\. limit-11\.png/)).toBeNull();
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

async function acceptFields() {
  for (let i = 0; i < 5; i++) {
    const buttons = await screen.findAllByRole("button", { name: "Đúng", exact: true });
    await waitFor(() => expect(screen.getAllByRole("button", { name: "Đúng", exact: true }).some(b=>!b.hasAttribute("disabled"))).toBe(true));
    fireEvent.click(screen.getAllByRole("button", { name: "Đúng", exact: true }).find(b => !b.hasAttribute("disabled"))!);
    await waitFor(() => expect(screen.queryByText("Đang kiểm tra thay đổi…")).not.toBeInTheDocument());
  }
}
describe("Confirm", () => {
  it("does not submit until user confirms, sends edited values", async () => {
    confirmation();
    await screen.findByText(text.confirm.heading);
    expect(screen.getByRole("button", { name: text.confirm.submit })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: `Sửa ${text.confirm.received}` }));
    fireEvent.change(screen.getByLabelText(text.confirm.received), { target: { value: "8000000" } });
    fireEvent.click(screen.getByRole("button", { name: "Lưu", exact: true }));
    await acceptFields();
    fireEvent.click(screen.getByRole("checkbox", { name: text.confirm.confirmAll }));
    api.confirm.mockRejectedValue(new ApiError("TEST", "Kiểm thử"));
    fireEvent.click(screen.getByRole("button", { name: text.confirm.submit }));
    await waitFor(() => expect(api.confirm).toHaveBeenCalled());
    expect(api.confirm.mock.calls[0][1].field_overrides["fields.amount_received"]).toBe(8000000);
    expect(api.confirm.mock.calls[0][1].extraction_id).toBe("case01_clean");
  });
  it("shows derived values and only resubmits after explicit acceptance", async () => {
    confirmation(); await screen.findByText(text.confirm.heading);
    api.confirm.mockRejectedValueOnce(new ApiError("CONFIRM_DERIVED_REQUIRED", "Xác nhận suy ra", { fields: ["fields.amount_received"], amount_received: 8000000, repayment_schedule: [] }));
    await acceptFields();
    fireEvent.click(screen.getByRole("checkbox", { name: text.confirm.confirmAll })); fireEvent.click(screen.getByRole("button", { name: text.confirm.submit }));
    await screen.findByText(text.confirm.seeDerived);
    expect(api.confirm).toHaveBeenCalledTimes(1);
    api.confirm.mockRejectedValueOnce(new ApiError("TEST", "Kết thúc kiểm thử"));
    fireEvent.click(screen.getByRole("button", { name: text.confirm.acceptDerived }));
    await waitFor(() => expect(screen.getByRole("button", {name:text.confirm.submit})).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: text.confirm.submit }));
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


it("blocks final confirmation while an editor has an unsaved draft", async () => {
  confirmation(); await screen.findByText(text.confirm.heading);
  await acceptFields();
  fireEvent.click(screen.getByRole("checkbox", {name:text.confirm.confirmAll}));
  expect(screen.getByRole("button", {name:text.confirm.submit})).toBeEnabled();
  fireEvent.click(screen.getByRole("button", {name:`Sửa ${text.confirm.received}`}));
  expect(screen.getByRole("button", {name:text.confirm.submit})).toBeDisabled();
  expect(screen.getByText("Có bản sửa chưa lưu. Hãy Lưu hoặc Hủy trước khi xác nhận.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", {name:"Hủy",exact:true}));
  expect(api.confirm).not.toHaveBeenCalled();
});


it("keeps selected files and retries the same uploaded session after a provider error", async () => {
  api.scan.mockImplementation(async (_files, _lender, _signal, onPages) => {
    onPages({session_id:"retry-session", status:"uploaded", page_quality:[]});
    throw new ApiError("VISION_API_ERROR", "Dịch vụ tạm lỗi");
  });
  api.retryExtraction.mockRejectedValue(new ApiError("VISION_API_ERROR", "Dịch vụ vẫn lỗi"));
  render(<MemoryRouter><UploadScreen /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText(text.upload.choose), {target:{files:[png("kept.png")]}});
  chooseLender(); fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", {name:text.upload.start}));
  await screen.findByText("Dịch vụ tạm lỗi");
  expect(screen.getByText(/1. kept.png/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", {name:text.upload.start}));
  await screen.findByText("Dịch vụ vẫn lỗi");
  expect(api.scan).toHaveBeenCalledTimes(1);
  expect(api.retryExtraction.mock.calls[0][0]).toBe("retry-session");
});


it("starts a fresh session after expiry while keeping the selected files", async () => {
  api.scan.mockImplementation(async (_files, _lender, _signal, onPages) => {
    onPages({session_id:"expired-session",status:"uploaded",page_quality:[]});
    throw new ApiError("VISION_API_ERROR", "Lỗi lần đầu");
  });
  api.retryExtraction.mockRejectedValue(new ApiError("SESSION_EXPIRED", "Phiên đã hết hạn"));
  render(<MemoryRouter><UploadScreen /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText(text.upload.choose), {target:{files:[png("retained.png")]}});
  chooseLender(); fireEvent.click(screen.getByRole("checkbox"));
  const start = () => fireEvent.click(screen.getByRole("button",{name:text.upload.start}));
  start(); await screen.findByText("Lỗi lần đầu");
  start(); await screen.findByText("Phiên đã hết hạn");
  start(); await screen.findByText("Lỗi lần đầu");
  expect(api.scan).toHaveBeenCalledTimes(2);
  expect(api.retryExtraction).toHaveBeenCalledTimes(1);
  expect(screen.getByText(/1. retained.png/)).toBeInTheDocument();
});


it("shows recovered extraction warnings without accepting missing values automatically", async () => {
  confirmation([{field:"fields.interest",issue_codes:["value_error"],page:2}]);
  await screen.findByText("Một vài thông tin chưa đọc được rõ ràng.");
  expect(screen.getByText("Lãi ghi trên giấy: cần bạn kiểm tra lại (xem trang 2 của hợp đồng).")).toBeInTheDocument();
  expect(screen.queryByText(/fields\./)).not.toBeInTheDocument();
  expect(screen.getByRole("button", {name:text.confirm.submit})).toBeDisabled();
  expect(api.confirm).not.toHaveBeenCalled();
});


it("shows retained partial source facts on confirmation", async () => {
  api.review.mockResolvedValue({ fields: [], pending: [], pending_count: 0 });
  api.snapshot.mockResolvedValue({ session_id: "s1", status: "ready", extraction: {
    ...raw, source_facts: [{ field: "term", state: "partial", evidence: {
      page: 2, clause_id: "c2", quote: "Thời hạn vay: .... (một) năm" } }]
  }, classification: { scope: "needs_verification", lender_kind_user: "unknown", lender_kind: "individual" }, confirmed: null });
  render(<MemoryRouter initialEntries={["/sessions/s1/confirm"]}><Routes><Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen />} /></Routes></MemoryRouter>);
  expect(await screen.findByText("Thông tin một phần cần đối chiếu")).toBeInTheDocument();
  expect(screen.getByText("Thời hạn vay: .... (một) năm")).toBeInTheDocument();
  expect(screen.getByText(/Tài liệu khai báo loại bên cho vay/)).toBeInTheDocument();
});


it("reopens confirmed values without resending them as user overrides", async () => {
  const previous = (await import("../../backend/tests/fixtures/cases/case01_clean/confirmed.json")).default;
  api.snapshot.mockResolvedValue({ session_id: "s1", status: "confirmed", extraction: raw,
    classification: { scope: "in_scope", lender_kind_user: "individual", lender_kind: "individual" },
    confirmed: { ...previous, amount_received: { ...previous.amount_received, value: 9000000, source: "user_edited" } } });
  api.review.mockResolvedValue({ extraction_id: raw.extraction_id, pending_count: 0, pending: [], fields: [] });
  render(<MemoryRouter initialEntries={["/sessions/s1/confirm"]}><Routes><Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen />} /></Routes></MemoryRouter>);
  expect((await screen.findAllByText("9.000.000")).length).toBeGreaterThan(0);
  await waitFor(() => expect(api.review).toHaveBeenCalled());
  const edits = api.review.mock.calls[0][1];
  expect(edits.based_on_version).toBe(previous.version);
  expect(edits.field_overrides).toEqual({});
});

it("shows only the number of pending items and tints unconfirmed fields", async () => {
  confirmation();
  await screen.findByText(/mục chưa xác nhận/);
  expect(screen.queryByLabelText("Chuyển đến mục cần xác nhận")).not.toBeInTheDocument();
  expect(document.getElementById("fields.repayment")).toHaveClass("is-pending");
  expect(api.confirm).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: text.confirm.submit })).toHaveAttribute("aria-describedby", "confirm-reason");
});

it("tracks actual upload callbacks and preserves selected files after extraction fails", async () => {
  let fail: (error: Error) => void = () => {};
  api.scan.mockImplementation((_files, _lender, _signal, onPages, onPrepared) => {
    onPrepared({ originalBytes: 100, preparedBytes: 90, fallbackNames: [], files: [] });
    onPages({ session_id: "stage-test", page_quality: [] });
    return new Promise((_resolve, reject) => { fail = reject; });
  });
  const { container } = render(<MemoryRouter><UploadScreen /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText(text.upload.choose), { target: { files: [png("giu-lai.png")] } });
  chooseLender(); fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: text.upload.start }));
  await waitFor(() => expect(container.querySelector('.analysis-progress [aria-current="step"]')).toHaveTextContent("Đọc và trích xuất dữ liệu"));
  fail(new ApiError("TIMEOUT", "Dịch vụ đọc tài liệu chưa phản hồi."));
  expect(await screen.findByRole("alert")).toHaveTextContent("Dịch vụ đọc tài liệu chưa phản hồi.");
  expect(screen.getByText(/giu-lai.png/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: text.upload.start })).toBeEnabled();
});

it("keeps reviewed inputs when retrying a failed confirmation instead of reloading the session", async () => {
  api.confirm.mockRejectedValue(new ApiError("TEMPORARY", "Máy chủ tạm thời chưa lưu được dữ liệu."));
  confirmation();
  await acceptFields();
  fireEvent.click(screen.getByLabelText(text.confirm.confirmAll));
  fireEvent.click(screen.getByRole("button", {name:text.confirm.submit}));
  const retry = await screen.findByRole("button", {name:"Kiểm tra lại dữ liệu"});
  fireEvent.click(retry);
  await waitFor(() => expect(screen.getByRole("button", {name:text.confirm.submit})).toBeEnabled());
  expect(api.snapshot).toHaveBeenCalledTimes(1);
  expect(api.review.mock.calls.at(-1)?.[1].confirmed_fields).toHaveLength(5);
  expect(api.confirm).toHaveBeenCalledTimes(1);
});


it("requires decisions beyond the final checkbox and reaches report after explicit link and zero confirmation", async () => {
  const principal = raw.fields.principal_stated.value;
  const extraction = {...raw, unaccounted_amounts:[
    {id:"u1",amount:principal,page:1,clause_id:"c1",raw_text:`${principal} đồng`,context:`Lãi đơn trên gốc ${principal} đồng`},
    {id:"u2",amount:0,page:1,clause_id:"c1",raw_text:"0 đồng",context:"Phí hồ sơ bằng 0 đồng"}
  ]};
  const snapshot = {session_id:"s1", status:"ready", extraction, confirmed:null,
    classification:{scope:"in_scope", lender_kind_user:"individual",lender_kind:"individual"},
    draft:{extraction_id:raw.extraction_id,confirmed_fields:["principal_stated","amount_received","disbursement_date","interest","repayment"].map(n=>`fields.${n}`),field_overrides:{},money_item_decisions:[],unaccounted_decisions:[],review_required:true}};
  api.snapshot.mockResolvedValue(snapshot);
  api.review.mockImplementation(async (_id,edits)=>{
    const decisions=edits.unaccounted_decisions??[];
    const linked=decisions.some((d:{id:string;action:string;field?:string})=>d.id==="u1" && d.action==="part_of_field" && d.field==="fields.principal_stated");
    const ignored=decisions.some((d:{id:string;action:string;reason?:string})=>d.id==="u2" && d.action==="ignore" && d.reason?.trim());
    const issues=[...(!linked?[{field:"unaccounted_amounts[u1]",message:"Khoản u1: chọn số liệu phù hợp",candidate_fields:["fields.principal_stated"]}]:[]),...(!ignored?[{field:"unaccounted_amounts[u2]",message:"Khoản u2: xác nhận phí bằng 0",candidate_fields:[]}]:[])];
    return {fields:[],pending:issues.map(i=>i.field),pending_count:issues.length,issues};
  });
  const previous=(await import("../../backend/tests/fixtures/cases/case01_clean/confirmed.json")).default;
  api.confirm.mockResolvedValue({...snapshot,status:"confirmed",draft:null,confirmed:previous});
  render(<MemoryRouter initialEntries={["/sessions/s1/confirm"]}><Routes><Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen/>}/></Routes></MemoryRouter>);
  const card1=within(await screen.findByRole("heading", {name: /^Khoản 1:/}).then(h=>h.closest(".money-card") as HTMLElement));
  const card2=within(document.getElementById("unaccounted[u2]")!);
  // Hệ thống đề xuất sẵn: khoản 1 nằm trong gốc ghi giấy, khoản 2 bằng 0 nên không phải trả.
  expect(await card1.findByText(/đã nằm trong "Gốc ghi giấy"/)).toBeInTheDocument();
  expect(card2.getByText(/Không phải tiền bạn phải trả/)).toBeInTheDocument();
  expect(document.getElementById("unaccounted[u1]")).toHaveClass("is-pending");
  expect(screen.queryByText(/Khoản u[12]/)).not.toBeInTheDocument();

  const submit=()=>screen.getByRole("button",{name:text.confirm.submit});
  fireEvent.click(screen.getByLabelText(text.confirm.confirmAll));
  expect(submit()).toBeDisabled(); expect(api.confirm).not.toHaveBeenCalled();
  fireEvent.click(card1.getByRole("button",{name:"Đúng"}));
  await waitFor(()=>expect(document.getElementById("unaccounted[u1]")).toHaveClass("is-confirmed"));
  expect(submit()).toBeDisabled();
  fireEvent.click(card2.getByRole("button",{name:"Đúng"}));
  await waitFor(()=>expect(document.getElementById("unaccounted[u2]")).toHaveClass("is-confirmed"));
  expect(submit()).toBeDisabled(); // final consent must reflect the new decisions
  fireEvent.click(screen.getByLabelText(text.confirm.confirmAll));
  expect(submit()).toBeEnabled(); fireEvent.click(submit());
  await screen.findByRole("link",{name:text.confirm.goReport});
  const sent=api.confirm.mock.calls[0][1];
  expect(sent.unaccounted_decisions.find((d:{id:string})=>d.id==="u1").field).toBe("fields.principal_stated");
  expect(sent.unaccounted_decisions.find((d:{id:string})=>d.id==="u2")).toMatchObject({action:"ignore",field:null});
  expect(sent.money_item_decisions).toEqual([]);
});

it("lets the user override a suggestion and fills a valid choice immediately", async () => {
  const extraction = {...raw, unaccounted_amounts:[{id:"u2",amount:0,page:1,clause_id:"c1",raw_text:"0 đồng",context:"Phí hồ sơ bằng 0 đồng"}]};
  api.snapshot.mockResolvedValue({session_id:"s1", status:"ready", extraction, confirmed:null, classification:{scope:"in_scope", lender_kind_user:"individual"}});
  api.review.mockImplementation(async (_id,edits)=>{
    const ok=(edits.unaccounted_decisions??[]).some((d:{action:string;reason?:string})=>d.action==="ignore" && d.reason?.trim());
    return {fields:[],pending:ok?[]:["unaccounted_amounts[u2]"],pending_count:ok?0:1,issues:ok?[]:[{field:"unaccounted_amounts[u2]",message:"Khoản u2: chọn cách xử lý",candidate_fields:[]}]};
  });
  render(<MemoryRouter initialEntries={["/sessions/s1/confirm"]}><Routes><Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen/>}/></Routes></MemoryRouter>);
  await screen.findByRole("heading",{name:/^Khoản 1:/});
  const card=within(document.getElementById("unaccounted[u2]")!);
  fireEvent.click(await card.findByRole("button",{name:"Chọn cách khác"}));
  fireEvent.change(card.getByLabelText(text.confirm.chooseAction),{target:{value:"ignore"}});
  // Chọn "không phải tiền phải trả" điền sẵn lý do nên được tính là đã xử lý ngay.
  await waitFor(()=>expect(document.getElementById("unaccounted[u2]")).toHaveClass("is-confirmed"));
});

it("shows the recovery source page without claiming the removed amount is verified",async()=>{
  api.snapshot.mockResolvedValue({session_id:"s1",status:"ready",extraction:{...raw,recovery_issues:[
    {field:"fields.interest",issue_codes:["unsupported_optional_interest_amount"],page:null,evidence:{page:3,clause_id:"c3",quote:"Lãi suất 12%/năm"}}
  ]},classification:{scope:"in_scope",lender_kind_user:"individual"},confirmed:null});
  api.review.mockResolvedValue({fields:[],pending:[],pending_count:0});
  render(<MemoryRouter initialEntries={["/sessions/s1/confirm"]}><Routes><Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen/>}/></Routes></MemoryRouter>);
  expect(await screen.findByText(/Số tiền lãi chưa tìm thấy trong đoạn văn bản.*xem trang 3/)).toBeInTheDocument();
  expect(screen.queryByText(/Chưa xác minh được vị trí trích dẫn/)).not.toBeInTheDocument();
});
