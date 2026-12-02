import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import DocumentViewer from "../src/components/common/DocumentViewer";
import FieldEditor from "../src/components/confirm/FieldEditor";

describe("Document review", () => {
  it("opens the selected page and sends a source selection back to the editor", () => {
    const selected = vi.fn(); const page = vi.fn();
    render(<DocumentViewer pages={["/p1", "/p2"]} activePage={2} onPageChange={page} onSelect={selected} highlights={[{id:"fee", page:2, label:"Phí"}]} />);
    expect(screen.getByRole("img", { name:"Trang 2" })).toHaveAttribute("src", "/p2");
    fireEvent.click(screen.getByRole("button", { name:"Phí" }));
    expect(selected).toHaveBeenCalledWith("fee");
    fireEvent.click(screen.getByRole("button", { name:"Trang 1" }));
    expect(page).toHaveBeenCalledWith(1);
  });
  it("cancels a local draft without changing confirmed data and saves with Enter", () => {
    const changed = vi.fn();
    render(<FieldEditor label="Gốc" value={100} source={{status:"found"}} onChange={changed} />);
    fireEvent.click(screen.getByRole("button", { name:"Sửa Gốc" }));
    fireEvent.change(screen.getByLabelText("Gốc"), {target:{value:"200"}});
    fireEvent.keyDown(screen.getByLabelText("Gốc"), {key:"Escape"});
    expect(changed).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name:"Sửa Gốc" }));
    expect(screen.getByLabelText("Gốc")).toHaveValue(100);
    fireEvent.change(screen.getByLabelText("Gốc"), {target:{value:"300"}});
    fireEvent.keyDown(screen.getByLabelText("Gốc"), {key:"Enter"});
    expect(changed).toHaveBeenCalledWith(300);
  });
});
