import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import ReportScreen from "../src/screens/ReportScreen";

const api = vi.hoisted(() => ({ apiRequest: vi.fn() }));
vi.mock("../src/api/client", async original => ({ ...await original<object>(), ...api }));
const snapshot = { classification:{scope:"in_scope",input_hash:"class"},confirmed:{hash:"confirmed"} };
const report = { input_hash:"confirmed", verdict:"caution", headline:"Cần làm rõ phí",
  disclaimer:"Đây là cảnh báo sớm.", branch_status:{rule_engine:"ok",clause_analysis:"ok"},
  numbers:{amount_received:8000000,total_paid:10300000,legal_rate:"1.14",show_multiple:false,cap_multiple:null},
  breakdown:null,findings:[{id:"f1",type:"unfavorable_clause", title:"Phí hồ sơ",impact:"Làm giảm thực nhận",
    explanation:"Khoản phí được trừ trước.",quote:{text:"Phí hồ sơ 2.000.000đ",page:1},
    citations:[{chunk_id:"law",label:"Căn cứ được kiểm tra",url:"https://example.test/law"}],questions_for_lender:[]}],
  glossary:[],questions_for_lender:[] };
function mount() {
  return render(<MemoryRouter initialEntries={["/sessions/s1/report"]}><Routes>
    <Route path="/sessions/:sessionId/report" element={<ReportScreen/>}/>
    <Route path="/upload" element={<p>Trang tải hợp đồng</p>}/>
  </Routes></MemoryRouter>);
}
beforeEach(() => { vi.clearAllMocks(); api.apiRequest.mockImplementation(async(path:string) => path.endsWith("/extraction") ? snapshot : report); });

it("renders backend verdict, numbers, original quote and citations", async() => {
  mount(); await screen.findByText("Cần làm rõ phí");
  expect(screen.getByText("8.000.000 đ")).toBeInTheDocument();
  expect(screen.getByText("Phí hồ sơ 2.000.000đ")).toBeInTheDocument();
  expect(screen.getByRole("link",{name:"Căn cứ được kiểm tra"})).toHaveAttribute("href","https://example.test/law");
  expect(screen.getByText(report.disclaimer)).toBeInTheDocument();
});
it("does not show a report calculated from an older confirmation", async() => {
  api.apiRequest.mockImplementation(async(path:string)=>path.endsWith("/extraction")?{...snapshot,confirmed:{hash:"new"}}:report);
  mount(); await screen.findByText(/Số liệu đã thay đổi/);
  expect(screen.queryByText("8.000.000 đ")).toBeNull();
});
it("allows outside-scope report without confirmed loan and does not invent numbers", async() => {
  api.apiRequest.mockImplementation(async(path:string)=>path.endsWith("/extraction")?
    {classification:{scope:"out_of_scope",input_hash:"outside"},confirmed:null}:
    {...report,input_hash:"outside",verdict:"insufficient",headline:"Hợp đồng ngoài phạm vi",numbers:null,findings:[]});
  mount(); await screen.findByText("Hợp đồng ngoài phạm vi");
  expect(screen.queryByText("Tiền thực nhận")).toBeNull();
});
it("displays incomplete analysis and retries only when explicitly requested", async()=>{
  api.apiRequest.mockImplementation(async(path:string)=>path.endsWith("/extraction")?snapshot:
    {...report,verdict:"insufficient",branch_status:{rule_engine:"ok",clause_analysis:"timeout"}});
  mount(); const retry=await screen.findByRole("button",{name:"Thử lại phân tích điều khoản"});
  expect(api.apiRequest.mock.calls.some(([p])=>p.endsWith("/retry"))).toBe(false);
  fireEvent.click(retry);
  await waitFor(()=>expect(api.apiRequest.mock.calls.some(([p,o])=>p.endsWith("/retry") && o.method==="POST")).toBe(true));
});
it("requires confirmation before deleting only the current session", async()=>{
  mount(); await screen.findByText("Cần làm rõ phí");
  fireEvent.click(screen.getByRole("button",{name:"Xóa dữ liệu phiên này"}));
  expect(api.apiRequest.mock.calls.some(([,o])=>o.method==="DELETE")).toBe(false);
  fireEvent.click(screen.getByRole("button",{name:"Đồng ý xóa"}));
  await screen.findByText("Trang tải hợp đồng");
  expect(api.apiRequest).toHaveBeenCalledWith("/sessions/s1",{method:"DELETE"});
});

it("retains sourced observations with null numbers and distinguishes partial review", async()=>{
  api.apiRequest.mockImplementation(async(path:string)=>path.endsWith("/extraction")?snapshot:
    {...report,numbers:null,findings:[],clause_review:{status:"partial",reviewed_clauses:4,total_clauses:6,evidence_needs_review:true,scope_needs_verification:true},observations:[{kind:"repayment_rule",explanation:"Quy tắc vẫn được giữ.",evidence:[{page:3,clause_id:"c3",quote:"Trả tài sản khi đến hạn."}],applicability:[{page:3,clause_id:"c3",quote:"Nếu chọn vay vật"}]}]});
  mount(); await screen.findByText("Quy tắc vẫn được giữ.");
  expect(screen.getByText("Trả tài sản khi đến hạn.")).toBeInTheDocument();
  expect(screen.getByText("Nếu chọn vay vật")).toBeInTheDocument();
  expect(screen.getByText(/Rà soát chưa đầy đủ/)).toBeInTheDocument();
  expect(screen.queryByText(/Phần rà soát điều khoản đã hoàn tất/)).toBeNull();
  expect(screen.queryByText("Tiền thực nhận")).toBeNull();
});
it.each(["error","timeout","skipped","pending"])("does not claim success for backend %s",async(status)=>{
  api.apiRequest.mockImplementation(async(path:string)=>path.endsWith("/extraction")?snapshot:
    {...report,branch_status:{rule_engine:"ok",clause_analysis:status},clause_review:{status:"completed_no_findings"}});
  mount(); await screen.findByText("Cần làm rõ phí");
  expect(screen.queryByText(/Đã xử lý các đoạn trong phạm vi/)).toBeNull();
});

it("does not render punctuation-only evidence or empty observations",async()=>{
  api.apiRequest.mockImplementation(async(path:string)=>path.endsWith("/extraction")?snapshot:
    {...report,findings:[{...report.findings[0],quote:{text:">",page:1}}],observations:[{kind:"template_blank",explanation:"Should be hidden",evidence:[{page:1,clause_id:"c1",quote:">"}]}]});
  mount(); await screen.findByText("Cần làm rõ phí");
  expect(screen.queryByText("Should be hidden")).toBeNull();
  expect(document.querySelector("blockquote")).toBeNull();
});

it("groups administrative missing fields by party without losing either source",async()=>{
  const missing=(who:string,page:number) => ({kind:"template_blank",subject:"Ngày cấp",owner:who,group:"parties",explanation:"Chưa có ngày cấp giấy tờ",evidence:[{page,clause_id:`c${page}`,quote:`Ngày cấp: [...] của bên ${who}`}],applicability:[]});
  api.apiRequest.mockImplementation(async(path:string)=>path.endsWith("/extraction")?snapshot:{...report,observations:[missing("lender",1),missing("borrower",2)]});
  mount(); await screen.findByText(/Thông tin các bên · Bên cho vay/);
  expect(screen.getByText(/Thông tin các bên · Bên đi vay/)).toBeInTheDocument();
  expect(screen.getByText("Ngày cấp: [...] của bên lender")).toBeInTheDocument();
  expect(screen.getByText("Ngày cấp: [...] của bên borrower")).toBeInTheDocument();
});
