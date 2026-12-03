import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import AnalysisProgress from "../src/components/upload/AnalysisProgress";
import { describeProgress, type ProgressEvent } from "../src/i18n/progress";

afterEach(() => vi.useRealTimers());

const T0 = Date.parse("2026-12-02T08:00:00Z");
const ev = (s: number, code: string, extra: Partial<ProgressEvent> = {}): ProgressEvent =>
  ({ at: new Date(T0 + s * 1000).toISOString(), code, ...extra } as ProgressEvent);

const photoRun = [
  ev(0, "start", { step: "vision_pages", pages: 3 }),
  ev(0, "llm_start", { step: "read_page", model: "gemini:a", fallback_index: 0 }),
  ev(3, "llm_result", { step: "read_page", outcome: "accepted", ms: 2600 }),
  ev(3, "llm_start", { step: "read_page", model: "gemini:a", fallback_index: 0 }),
  ev(5, "llm_result", { step: "read_page", outcome: "LLM_API_ERROR", fallback_index: 0 }),
  ev(5, "llm_wait", { step: "read_page", fallback_index: 0, count: 3 }),
];

it("turns real events into sub-steps, page counts and a readable log (no LLM, no content)", () => {
  const view = describeProgress(photoRun);
  expect(view.pages).toBe(3);
  expect(view.pagesDone).toBe(1);
  expect(view.steps.map(s => s.state)).toEqual(["active", "pending", "pending", "pending"]);
  expect(view.steps[0].detail).toBe("1/3 trang");
  expect(view.current).toMatch(/quá tải — chờ 3 giây rồi thử lại/);
  expect(view.log[0].tone).toBe("warn");
  expect(view.log.map(l => l.text)).toContain("Đã đọc xong 1/3 trang sau 2,6 giây");
});

it("PDF text path: no page reading, facts by backup service, isolated fields, then done", () => {
  const view = describeProgress([
    ev(0, "start", { step: "vision_pages", pages: 3 }),
    ev(0, "llm_start", { step: "extract_facts", model: "gemini:a", fallback_index: 0 }),
    ev(2, "llm_result", { step: "extract_facts", outcome: "LLM_TIMEOUT", fallback_index: 0 }),
    ev(2, "llm_start", { step: "extract_facts", model: "fosta:b", fallback_index: 1 }),
    ev(90, "llm_result", { step: "extract_facts", outcome: "accepted", fallback_index: 1, ms: 88000 }),
    ev(90, "validate", { attempt: 1 }),
    ev(90, "isolated", { attempt: 1, count: 1 }),
    ev(90, "classify"),
    ev(90, "done"),
  ]);
  expect(view.steps.map(s => s.state)).toEqual(["done", "done", "done", "done"]);
  expect(view.steps[0].detail).toBe("Dùng chữ có sẵn trong tệp PDF");
  expect(view.steps[2].detail).toBe("1 trường cần bạn đối chiếu");
  expect(view.log.map(l => l.text).join("\n")).toMatch(/Dịch vụ AI chính phản hồi quá lâu/);
  expect(view.log.map(l => l.text).join("\n")).toMatch(/Dịch vụ dự phòng 1 đã trả kết quả sau 88 giây/);
  expect(view.current).toBe("Đã đọc xong hợp đồng");
});

it("failure is explained in plain Vietnamese", () => {
  const view = describeProgress([ev(0, "start", { pages: 1 }), ev(5, "failed", { error_code: "LLM_ALL_PROVIDERS_FAILED" })]);
  expect(view.current).toBe("Chưa đọc được: mọi dịch vụ AI đều đang lỗi hoặc quá tải");
  expect(view.steps.every(s => s.state !== "active")).toBe(true);
});

it("panel shows what the server is doing (without model names), a heartbeat and warns when updates stop", () => {
  vi.useFakeTimers();
  vi.setSystemTime(T0 + 6000);
  const data = { session_id: "s", status: "extracting", generation: 2, server_time: new Date(T0 + 6000).toISOString(),
    events: [...photoRun.slice(0, 4)] };
  const { container, unmount } = render(<AnalysisProgress stage={2} progress={{ data, lastContact: T0 + 6000, clockOffsetMs: 0 }} />);
  expect(screen.getByRole("status")).toHaveTextContent("Đang đọc nội dung trang (đã xong 1/3)");
  expect(screen.queryByText(/Mô hình|gemini:a/)).toBeNull();
  expect(screen.getByText(/Máy chủ đang hoạt động/)).toBeInTheDocument();
  expect(container.querySelector('[aria-current="step"]')).toHaveTextContent("Đọc và trích xuất dữ liệu");
  expect(container.querySelector('[role="progressbar"]')).toBeNull(); // không có phần trăm giả
  act(() => vi.advanceTimersByTime(12000));
  expect(screen.getByText(/Chưa nhận được cập nhật 12 giây/)).toBeInTheDocument();
  unmount();
});
