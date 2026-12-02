import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import AnalysisProgress from "../src/components/upload/AnalysisProgress";
import { ApiError } from "../src/api/client";
import { errorMessage, readableMessage } from "../src/i18n/errors";

afterEach(() => vi.useRealTimers());
it("shows elapsed time without a fake completion percentage or legal-analysis stage", () => {
  vi.useFakeTimers();
  const { container, rerender, unmount } = render(<AnalysisProgress stage={0} />);
  expect(container.querySelector('[aria-current="step"]')).toHaveTextContent("Chuẩn bị tài liệu");
  rerender(<AnalysisProgress stage={1} />);
  expect(container.querySelector('[aria-current="step"]')).toHaveTextContent("Tải tài liệu lên");
  rerender(<AnalysisProgress stage={2} />);
  expect(container.querySelector('[aria-current="step"]')).toHaveTextContent("Đọc và trích xuất dữ liệu");
  act(() => vi.advanceTimersByTime(46000));
  expect(screen.getByText(/Đã chờ 46 giây/)).toBeInTheDocument();
  expect(screen.getByText(/Yêu cầu đang mất nhiều thời gian/)).toBeInTheDocument();
  expect(container.querySelector('[role="progressbar"]')).toBeNull();
  unmount();
  expect(vi.getTimerCount()).toBe(0);
});
it("translates validation paths while keeping a diagnostic identifier", () => {
  expect(readableMessage("Dữ liệu còn thiếu: fields.repayment, money_items[m3], unaccounted_amounts[u1]. Mã: e8f2ff370fd6"))
    .toBe("Dữ liệu còn thiếu: Lịch trả, Khoản thu cần xác nhận, Số tiền cần làm rõ. Mã: e8f2ff370fd6");
  expect(errorMessage(new ApiError("REPORT_STALE", "Số liệu đã thay đổi."))).toBe("Số liệu đã thay đổi.");
  expect(errorMessage(new TypeError("Failed to fetch"))).toContain("Không kết nối được máy chủ");
});
