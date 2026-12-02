import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { components } from "../src/api/types.gen";
import FieldExplanation from "../src/components/confirm/FieldExplanation";
import ConfirmationHistory from "../src/components/confirm/ConfirmationHistory";

const field: components["schemas"]["FieldExplanation-Output"] = {
  path: "fields.amount_received", extraction_id: "ex1", original_value_json: "10000000",
  current_value_json: "9000000", source: "user_edited", changed_from_extraction: true,
  source_text: "Nhận 10 triệu đồng", sources: [{ extraction_id: "ex1", location_checked: true,
    context_only: true, evidence: { page: 2, clause_id: "c1", quote: "Nhận 10 triệu đồng", bbox: null } }],
  component_paths: ["fields.amount_received"], reason_codes: ["USER_VALUE_NOT_SOURCE_QUOTE"],
  dependency_paths: [], confirmed_version: 2,
};

describe("Intake explanations", () => {
  it("separates original and edited values and opens the evidence page", () => {
    const onPage = vi.fn();
    render(<FieldExplanation explanation={field} onPage={onPage} />);
    fireEvent.click(screen.getByText(/Vì sao có giá trị này/));
    expect(screen.getByText("10.000.000")).toBeInTheDocument();
    expect(screen.getByText("9.000.000")).toBeInTheDocument();
    expect(screen.getByText(/không coi câu gốc là bằng chứng cho giá trị mới/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Xem trang nguồn 2" }));
    expect(onPage).toHaveBeenCalledWith(2);
  });
  it("does not navigate to an unverified source or present confidence as correctness", () => {
    const invalid = { ...field, sources: field.sources.map(s => ({ ...s, location_checked: false })) };
    render(<FieldExplanation explanation={invalid} onPage={vi.fn()} />);
    fireEvent.click(screen.getByText(/Vì sao có giá trị này/));
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByText(/Chưa khớp vị trí nguồn/)).toBeInTheDocument();
    expect(screen.getByText(/không phải điểm chính xác hoặc kết luận pháp lý/)).toBeInTheDocument();
  });
  it("discloses missing and truncated history", () => {
    render(<ConfirmationHistory explanation={{ explanation_version: "intake-v1", extraction_id: "ex1",
      confirmed_version: 3, confirmed_hash: "hash3", classification_hash: "class1", fields: [],
      changes: [], dispositions_json: "{}", history_truncated: true, history_complete: false }} />);
    fireEvent.click(screen.getByText(/Lịch sử xác nhận/));
    expect(screen.getByText(/Không có lịch sử đầy đủ/)).toBeInTheDocument();
    expect(screen.getByText(/Lịch sử đã được rút gọn/)).toBeInTheDocument();
  });
});

it("identifies Vision transcription without claiming image verification", () => {
  const vision = { ...field, sources: field.sources.map(s => ({ ...s,
    reading_method: "vision", reader_model: "test:vision", image_sha256: "a".repeat(64) })) };
  render(<FieldExplanation explanation={vision} onPage={vi.fn()} />);
  fireEvent.click(screen.getByText(/Vì sao có giá trị này/));
  expect(screen.getByText(/Vision đọc ảnh/)).toHaveTextContent("test:vision");
  expect(screen.getByText(/Câu trích chưa được xác minh độc lập/)).toBeInTheDocument();
});
