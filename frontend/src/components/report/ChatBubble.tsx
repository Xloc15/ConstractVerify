import { useEffect, useRef, useState } from "react";
import { MessageSquare, X } from "lucide-react";
import type { components } from "../../api/types.gen";
import ContractChat from "./ContractChat";
import { chatText } from "../../i18n/chat";

type Report = components["schemas"]["Report"];

// Bong bóng chat cố định ở góc màn hình: hỏi về hợp đồng ở bất kỳ vị trí nào của báo cáo, không
// phải cuộn xuống cuối trang. Khung chat chỉ tải lịch sử khi mở lần đầu và được giữ lại khi đóng.
export default function ChatBubble({ chatPath, report, saved = false }: { chatPath: string; report: Report; saved?: boolean }) {
  const [open, setOpen] = useState(false);
  const [mounted, setMounted] = useState(false);
  const fab = useRef<HTMLButtonElement>(null);
  const close = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    close.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  function toggle(next: boolean) {
    if (next) setMounted(true);
    setOpen(next);
    if (!next) requestAnimationFrame(() => fab.current?.focus());
  }

  return <>
    <button ref={fab} type="button" className={`chat-fab ${open ? "hidden" : ""}`} aria-expanded={open} aria-controls="chat-drawer"
      onClick={() => toggle(true)}>
      <MessageSquare size={22} aria-hidden="true" /><span>{chatText.heading}</span>
    </button>
    {mounted && <div id="chat-drawer" className="chat-drawer" role="dialog" aria-modal="false" aria-label={chatText.heading} hidden={!open}>
      <button ref={close} type="button" className="chat-drawer-close" aria-label="Đóng khung hỏi đáp" onClick={() => toggle(false)}><X size={18} aria-hidden="true" /></button>
      <ContractChat chatPath={chatPath} report={report} saved={saved} />
    </div>}
  </>;
}
