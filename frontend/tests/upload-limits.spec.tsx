import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DEFAULT_LIMITS, limitProblem } from "../src/api/config";
import { vi as text } from "../src/i18n/vi";
import UploadScreen from "../src/screens/UploadScreen";

vi.mock("../src/api/intake", () => ({ retryExtraction: vi.fn(), scan: vi.fn() }));
beforeEach(() => { URL.createObjectURL = vi.fn(() => "blob:test"); URL.revokeObjectURL = vi.fn(); });

const MB = 1024 * 1024;
function file(name: string, bytes: number) {
  const f = new File(["x"], name, { type: name.endsWith(".pdf") ? "application/pdf" : "image/jpeg" });
  Object.defineProperty(f, "size", { value: bytes });
  return f;
}

describe("limitProblem", () => {
  const limits = { ...DEFAULT_LIMITS, max_upload_mb: 30, max_pages: 10 };

  it("chấp nhận đúng bằng giới hạn", () => {
    expect(limitProblem([file("a.pdf", 30 * MB)], limits)).toBeNull();
  });

  it("báo quá dung lượng và chỉ ra tệp tự nó đã quá giới hạn", () => {
    expect(limitProblem([file("small.jpg", MB), file("scan.pdf", 31 * MB)], limits))
      .toEqual({ kind: "size", bytes: 32 * MB, oversized: ["scan.pdf"] });
  });

  it("báo quá dung lượng tổng khi không tệp nào tự quá giới hạn", () => {
    const files = [file("a.jpg", 16 * MB), file("b.jpg", 16 * MB)];
    expect(limitProblem(files, limits)).toEqual({ kind: "size", bytes: 32 * MB, oversized: [] });
  });

  it("báo quá số tệp", () => {
    const files = Array.from({ length: 11 }, (_, i) => file(`p${i}.jpg`, MB));
    expect(limitProblem(files, limits)).toEqual({ kind: "files", count: 11 });
  });
});

describe("Màn tải lên", () => {
  function choose(...files: File[]) {
    render(<MemoryRouter><UploadScreen /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText(text.upload.choose), { target: { files } });
  }

  it("cảnh báo cụ thể khi tệp vượt giới hạn và không nhận tệp đó", () => {
    choose(file("hopdongvay.pdf", 31 * MB));
    const alert = screen.getByRole("alert");
    expect(alert.textContent).toContain("vượt giới hạn 30 MB");
    expect(alert.textContent).toContain("Tệp quá lớn: hopdongvay.pdf");
    expect(screen.queryByText("Tài liệu đã chọn")).toBeNull();
  });

  it("nhận tệp trong giới hạn", () => {
    choose(file("hopdongvay.pdf", 14.4 * MB));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByText("Tài liệu đã chọn")).toBeTruthy();
  });
});
