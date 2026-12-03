import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import ContractChat from "../src/components/report/ContractChat";
import { ApiError } from "../src/api/client";
import { suggestedQuestions } from "../src/i18n/chat";

const api = vi.hoisted(() => ({ apiRequest: vi.fn() }));
vi.mock("../src/api/client", async original => ({ ...await original<object>(), ...api }));
const auth = vi.hoisted(() => ({ user: { id: "u1", display_name: "Lan", provider: "dev" } as null | { id: string; display_name: string; provider: string } }));
vi.mock("../src/auth/AuthProvider", () => ({
  useAuth: () => ({ state: { user: auth.user, google_enabled: true, dev_login_enabled: false, retention_days: 90 }, loginError: null,
    refresh: async () => {}, logout: async () => {} }),
}));

const report = {
  input_hash: "h1", verdict: "caution", headline: "", disclaimer: "", branch_status: {},
  numbers: { amount_received: 1 }, breakdown: null, glossary: [{ term: "Lãi suất danh nghĩa", meaning: "" }],
  questions_for_lender: [], findings: [{ id: "f1", title: "Phí hồ sơ trừ trước", citations: [], questions_for_lender: [] }],
} as never;

const answer = {
  answer: "Phí hồ sơ được trừ ngay khi giải ngân nên bạn nhận ít hơn số tiền vay.",
  outcome: "answered", questions_left: 19, report_input_hash: "h1",
  citations: [
    { kind: "clause", ref: "c2", label: "Điều khoản trang 1", text: "Bên A thu phí hồ sơ khi giải ngân.", page: 1 },
    { kind: "legal", ref: "blds-468", label: "BLDS 2015, Điều 468", text: "Lãi suất vay do các bên thỏa thuận…", url: "https://example.test/blds" },
  ],
};

function respond(post: (body: { message: string }) => unknown) {
  api.apiRequest.mockImplementation(async (path: string, init?: RequestInit) => {
    if (init?.method === "POST") return post(JSON.parse(String(init.body)));
    return { session_id: "s1", turns: [], questions_left: 20 };
  });
}

beforeEach(() => vi.clearAllMocks());

it("suggests questions built from the report by code", () => {
  const q = suggestedQuestions(report);
  expect(q[0]).toBe('Vì sao hợp đồng được đánh giá là "cần cân nhắc"?');
  expect(q).toContain('Giải thích giúp tôi điểm "Phí hồ sơ trừ trước".');
  expect(q.length).toBeLessThanOrEqual(4);
});

it("sends a question, shows the checked answer with openable sources and questions left", async () => {
  respond(() => answer);
  render(<ContractChat chatPath="/sessions/s1/chat" report={report} />);
  expect(await screen.findByText("Còn 20 câu hỏi")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/Ví dụ/), { target: { value: "Phí hồ sơ ảnh hưởng gì?" } });
  fireEvent.click(screen.getByRole("button", { name: "Gửi" }));
  expect(await screen.findByText(answer.answer)).toBeInTheDocument();
  expect(screen.getByText("Phí hồ sơ ảnh hưởng gì?")).toBeInTheDocument();
  expect(screen.getByText("Còn 19 câu hỏi")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Điều khoản trang 1"));
  expect(screen.getByText("Bên A thu phí hồ sơ khi giải ngân.")).toBeVisible();
  expect(screen.getByRole("link", { name: "Mở văn bản gốc" })).toHaveAttribute("href", "https://example.test/blds");
  expect(api.apiRequest).toHaveBeenCalledWith("/sessions/s1/chat", expect.objectContaining({ method: "POST" }));
});

it("a suggestion chip asks directly; guarded answers are labelled", async () => {
  respond(({ message }) => ({ ...answer, answer: `Trả lời: ${message}`, outcome: "guarded", citations: [] }));
  render(<ContractChat chatPath="/sessions/s1/chat" report={report} />);
  const chip = await screen.findByRole("button", { name: /Vì sao hợp đồng được đánh giá/ });
  fireEvent.click(chip);
  expect(await screen.findByText(/Không kiểm chứng được từ dữ liệu/)).toBeInTheDocument();
  await waitFor(() => expect(screen.queryByRole("button", { name: /Vì sao hợp đồng được đánh giá/ })).toBeNull());
});

it("keeps the typed question when sending fails and disables input when the limit is reached", async () => {
  respond(() => { throw new ApiError("CHAT_LIMIT_REACHED", "Bạn đã dùng hết số câu hỏi cho hợp đồng này."); });
  render(<ContractChat chatPath="/sessions/s1/chat" report={report} />);
  await screen.findByText("Còn 20 câu hỏi");
  const box = screen.getByLabelText(/Ví dụ/);
  fireEvent.change(box, { target: { value: "Câu hỏi của tôi" } });
  fireEvent.keyDown(box, { key: "Enter" });
  expect(await screen.findByRole("alert")).toHaveTextContent("Bạn đã dùng hết số câu hỏi");
  expect(screen.getByLabelText(/Ví dụ/)).toHaveValue("Câu hỏi của tôi");
});

it("restores the conversation from history; zero questions left hides the form", async () => {
  api.apiRequest.mockResolvedValue({ session_id: "s1", questions_left: 0, turns: [
    { role: "user", content: "Câu cũ", citations: [], outcome: null, created_at: "2026-12-02T00:00:00Z" },
    { role: "assistant", content: "Trả lời cũ", citations: [], outcome: "answered", created_at: "2026-12-02T00:00:00Z" },
  ] });
  render(<ContractChat chatPath="/sessions/s1/chat" report={report} />);
  expect(await screen.findByText("Trả lời cũ")).toBeInTheDocument();
  expect(screen.getByText(/đã dùng hết số câu hỏi/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Gửi" })).toBeNull();
});

it("chat bubble opens a floating panel on demand, keeps the conversation and closes with Escape", async () => {
  const { default: ChatBubble } = await import("../src/components/report/ChatBubble");
  api.apiRequest.mockResolvedValue({ session_id: "s1", questions_left: 20, turns: [
    { role: "assistant", content: "Trả lời cũ", citations: [], outcome: "answered", created_at: "2026-12-02T00:00:00Z" },
  ] });
  render(<ChatBubble chatPath="/sessions/s1/chat" report={report} />);
  expect(api.apiRequest).not.toHaveBeenCalled(); // chưa mở thì chưa tải lịch sử
  fireEvent.click(screen.getByRole("button", { name: /Hỏi về hợp đồng này/ }));
  expect(await screen.findByText("Trả lời cũ")).toBeInTheDocument();
  expect(screen.getByRole("dialog", { name: "Hỏi về hợp đồng này" })).toBeVisible();
  fireEvent.keyDown(document, { key: "Escape" });
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  fireEvent.click(screen.getByRole("button", { name: /Hỏi về hợp đồng này/ }));
  expect(screen.getByText("Trả lời cũ")).toBeInTheDocument();
  expect(api.apiRequest).toHaveBeenCalledTimes(1); // mở lại không tải lại
});

it("asks a guest to log in before using the assistant and keeps the question", async () => {
  const { default: ChatBubble } = await import("../src/components/report/ChatBubble");
  const { askAssistant } = await import("../src/components/report/chatEvents");
  auth.user = null;
  try {
    render(<MemoryRouter><ChatBubble chatPath="/sessions/s1/chat" report={report} /></MemoryRouter>);
    askAssistant("Tất toán là gì?");
    expect(await screen.findByText("Đăng nhập để trò chuyện với trợ lý AI")).toBeInTheDocument();
    expect(screen.getByText("Tất toán là gì?")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Đăng nhập bằng Google/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Đăng nhập thử/ })).toBeNull();
    expect(api.apiRequest).not.toHaveBeenCalled();
  } finally { auth.user = { id: "u1", display_name: "Lan", provider: "dev" }; }
});

it("sends a question passed from the report once the history is loaded", async () => {
  const { default: ChatBubble } = await import("../src/components/report/ChatBubble");
  const { askAssistant } = await import("../src/components/report/chatEvents");
  respond(() => answer);
  render(<ChatBubble chatPath="/sessions/s1/chat" report={report} />);
  askAssistant("Lãi suất danh nghĩa là gì?");
  expect(await screen.findByText(answer.answer)).toBeInTheDocument();
  const posts = api.apiRequest.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(posts).toHaveLength(1);
  expect(JSON.parse(String(posts[0][1].body)).message).toBe("Lãi suất danh nghĩa là gì?");
});
