import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import DraftEditor from "../src/components/common/DraftEditor";

describe("Complex field drafts", () => {
  it("keeps edits local on cancel and commits only the saved object", () => {
    const save=vi.fn(); const editing=vi.fn();
    render(<DraftEditor label="Lãi" value={{rate:"0.1"}} onSave={save} onEditing={editing}>{(draft,setDraft) => <label>Tỷ lệ<input value={draft.rate} onChange={e => setDraft({rate:e.target.value})} /></label>}</DraftEditor>);
    fireEvent.click(screen.getByRole("button",{name:"Sửa Lãi"}));
    fireEvent.change(screen.getByLabelText("Tỷ lệ"),{target:{value:"0.2"}});
    expect(save).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button",{name:"Hủy"}));
    expect(save).not.toHaveBeenCalled(); expect(editing).toHaveBeenLastCalledWith(false);
    fireEvent.click(screen.getByRole("button",{name:"Sửa Lãi"}));
    expect(screen.getByLabelText("Tỷ lệ")).toHaveValue("0.1");
    fireEvent.change(screen.getByLabelText("Tỷ lệ"),{target:{value:"0.3"}});
    fireEvent.keyDown(screen.getByLabelText("Tỷ lệ"),{key:"Enter"});
    expect(save).toHaveBeenCalledWith({rate:"0.3"});
  });
});


it("formats contractual rates and term names for confirmation", async () => {
  const { summarize } = await import("../src/components/common/DraftEditor");
  expect(summarize({ rate: "0.12", period: "year" })).toContain("12%");
  expect(summarize({ fee_rate: "0" })).toContain("0%");
  expect(summarize({ term: { count: 365 }, prepayment: { fee_amount: 0 } })).toContain("Trả trước hạn");
});
