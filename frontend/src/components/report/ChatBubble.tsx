import { useEffect, useRef, useState } from "react";
import { BotMessageSquare, LogIn, X } from "lucide-react";
import { useLocation } from "react-router-dom";
import type { components } from "../../api/types.gen";
import { googleLoginUrl } from "../../api/account";
import { useAuth } from "../../auth/AuthProvider";
import { errorMessage } from "../../i18n/errors";
import { LOGIN_BENEFITS } from "../common/AccountMenu";
import ContractChat from "./ContractChat";
import { ASK_CHAT_EVENT } from "./chatEvents";
import { chatText } from "../../i18n/chat";

type Report = components["schemas"]["Report"];
type Queued = { id: number; text: string };

/** Khách mở trợ lý: giải thích vì sao cần đăng nhập và mời đăng nhập ngay tại chỗ. */
function LoginGate({ question }: { question?: string }) {
  const { state, loginDev } = useAuth();
  const location = useLocation();
  const [error, setError] = useState("");
  return <section className="panel contract-chat chat-gate" aria-labelledby="chat-heading">
    <div className="section-heading"><h2 id="chat-heading"><span className="chat-avatar bot" aria-hidden="true"><BotMessageSquare size={18} /></span>{chatText.heading}</h2></div>
    <div className="chat-gate-body">
      <span className="chat-gate-art" aria-hidden="true"><BotMessageSquare size={40} /></span>
      <h3>Đăng nhập để trò chuyện với trợ lý AI</h3>
      <p className="muted">Trợ lý trả lời riêng về hợp đồng bạn vừa kiểm tra, kèm nguồn để đối chiếu. Tính năng này dành cho người đã đăng nhập.</p>
      {question && <p className="chat-gate-question">Câu hỏi của bạn: <strong>{question}</strong></p>}
      <ul className="chat-gate-benefits">{LOGIN_BENEFITS.map(({ icon: Icon, text }) => <li key={text}><Icon size={16} aria-hidden="true" />{text}</li>)}</ul>
      <div className="actions">
        {state?.google_enabled && <a className="button primary" href={googleLoginUrl(location.pathname)}><LogIn size={16} aria-hidden="true" />Đăng nhập bằng Google</a>}
        {state?.dev_login_enabled && <button type="button" className="primary" onClick={() => void loginDev("Người dùng thử").catch(err => setError(errorMessage(err)))}><LogIn size={16} aria-hidden="true" />Đăng nhập thử (dev)</button>}
        {state && !state.google_enabled && !state.dev_login_enabled && <span className="muted">Máy chủ này chưa bật đăng nhập.</span>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  </section>;
}

// Bong bóng chat cố định ở góc màn hình: hỏi về hợp đồng ở bất kỳ vị trí nào của báo cáo, không
// phải cuộn xuống cuối trang. Khung chat chỉ tải lịch sử khi mở lần đầu và được giữ lại khi đóng.
// Nút "Hỏi trợ lý" trong báo cáo (thuật ngữ, điểm lưu ý) mở khung này với câu hỏi điền sẵn.
export default function ChatBubble({ chatPath, report, saved = false }: { chatPath: string; report: Report; saved?: boolean }) {
  const { state } = useAuth();
  const user = state?.user ?? null;
  const [open, setOpen] = useState(false);
  const [mounted, setMounted] = useState(false);
  const [queued, setQueued] = useState<Queued>();
  const fab = useRef<HTMLButtonElement>(null);
  const close = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    close.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  useEffect(() => {
    const onAsk = (e: Event) => {
      const text = (e as CustomEvent<string>).detail?.trim();
      if (!text) return;
      setQueued(q => ({ id: (q?.id ?? 0) + 1, text }));
      setMounted(true); setOpen(true);
    };
    window.addEventListener(ASK_CHAT_EVENT, onAsk);
    return () => window.removeEventListener(ASK_CHAT_EVENT, onAsk);
  }, []);

  function toggle(next: boolean) {
    if (next) setMounted(true);
    setOpen(next);
    if (!next) requestAnimationFrame(() => fab.current?.focus());
  }

  return <>
    <button ref={fab} type="button" className={`chat-fab ${open ? "hidden" : ""}`} aria-expanded={open} aria-controls="chat-drawer"
      onClick={() => toggle(true)}>
      <span className="chat-fab-icon" aria-hidden="true"><BotMessageSquare size={24} /></span><span>{chatText.heading}</span>
    </button>
    {mounted && <div id="chat-drawer" className="chat-drawer" role="dialog" aria-modal="false" aria-label={chatText.heading} hidden={!open}>
      <button ref={close} type="button" className="chat-drawer-close" aria-label="Đóng khung hỏi đáp" onClick={() => toggle(false)}><X size={18} aria-hidden="true" /></button>
      {user ? <ContractChat chatPath={chatPath} report={report} saved={saved} userName={user.display_name} queued={queued} />
        : <LoginGate question={queued?.text} />}
    </div>}
  </>;
}
