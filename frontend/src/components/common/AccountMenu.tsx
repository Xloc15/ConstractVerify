import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { Bot, ChevronDown, History, LogIn, LogOut, ShieldCheck, Sparkles, X } from "lucide-react";
import { googleLoginUrl, listHistory } from "../../api/account";
import { useAuth } from "../../auth/AuthProvider";
import { errorMessage } from "../../i18n/errors";
import "./account.css";

const NUDGE_KEY = "cvfy-login-nudge-dismissed";
export const LOGIN_BENEFITS = [
  { icon: Bot, text: "Hỏi trợ lý AI (chatbot) về từng điều khoản, thuật ngữ trong hợp đồng" },
  { icon: History, text: "Lưu và xem lại lịch sử các hợp đồng đã kiểm tra" },
  { icon: ShieldCheck, text: "Hỏi tiếp trợ lý trên bản đã lưu, kể cả khi phiên tạm đã hết hạn" },
] as const;

const initial = (name: string) => (name.trim()[0] ?? "?").toLocaleUpperCase("vi-VN");

/** Mở khung khi rê chuột (máy tính) hoặc bấm (điện thoại, bàn phím); đóng khi bấm ra ngoài/Esc. */
function usePopover() {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const timer = useRef<number>();
  const viaHover = useRef(false);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const hover = {
    onMouseEnter: () => {
      window.clearTimeout(timer.current);
      if (!open && window.matchMedia?.("(hover: hover)").matches) { viaHover.current = true; setOpen(true); }
    },
    // Chỉ tự đóng khung mở bằng rê chuột; khung đã bấm mở (đang nhập liệu) giữ nguyên.
    onMouseLeave: () => { window.clearTimeout(timer.current); if (viaHover.current) timer.current = window.setTimeout(() => setOpen(false), 260); },
  };
  /** Bấm khi khung đang mở do rê chuột thì "ghim" khung lại thay vì đóng. */
  const toggle = () => {
    // Đọc ref thay vì state: rê chuột và bấm có thể xảy ra trước khi state kịp cập nhật.
    if (viaHover.current) { viaHover.current = false; setOpen(true); return; }
    setOpen(o => !o);
  };
  return { open, setOpen, root, hover, toggle };
}

/** Khung thông tin người dùng: tên và số bản đang lưu trong lịch sử (tải khi mở khung). */
function UserCard({ name, onNavigate }: { name: string; onNavigate: () => void }) {
  const [count, setCount] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const c = new AbortController();
    listHistory(c.signal).then(list => setCount(list.items.length)).catch(() => { if (!c.signal.aborted) setFailed(true); });
    return () => c.abort();
  }, []);
  return <div id="account-card" className="account-panel account-card" role="dialog" aria-label="Thông tin tài khoản">
    <div className="account-card-head">
      <span className="account-avatar lg" aria-hidden="true">{initial(name)}</span>
      <p className="account-panel-title">{name}</p>
    </div>
    <dl className="account-facts">
      <div><dt>Tên</dt><dd>{name}</dd></div>
      <div><dt>Lịch sử</dt><dd>{failed ? "Chưa tải được" : count === null ? "Đang tải…" : count === 0 ? "Chưa lưu bản nào" : `Đang lưu ${count} bản`}</dd></div>
    </dl>
    <Link to="/history" className="account-google" onClick={onNavigate}><History size={16} aria-hidden="true" />Xem lịch sử</Link>
  </div>;
}

// Đăng nhập không bắt buộc để kiểm tra hợp đồng (ADR 0004); tài khoản mở thêm chatbot và lịch sử.
export default function AccountMenu() {
  const { state, loginError, loginDev, logout } = useAuth();
  const location = useLocation();
  const { open, setOpen, root, hover, toggle } = usePopover();
  const [name, setName] = useState("Người dùng thử");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [nudge, setNudge] = useState(false);

  useEffect(() => { if (loginError) setOpen(true); }, [loginError, setOpen]);
  // Khách: một lời gợi ý nhỏ, tự hiện một lần mỗi phiên trình duyệt, đóng được.
  useEffect(() => {
    if (!state || state.user) { setNudge(false); return; }
    let dismissed = false;
    try { dismissed = sessionStorage.getItem(NUDGE_KEY) === "1"; } catch { /* bộ nhớ bị chặn */ }
    if (dismissed) return;
    const t = window.setTimeout(() => setNudge(true), 1500);
    return () => window.clearTimeout(t);
  }, [state]);
  function dismissNudge() {
    setNudge(false);
    try { sessionStorage.setItem(NUDGE_KEY, "1"); } catch { /* bộ nhớ bị chặn */ }
  }

  if (!state) return null;
  const returnTo = location.pathname + location.search;
  const user = state.user;

  if (user) return <div className="account-menu">
    <Link to="/history" className="account-btn" aria-current={location.pathname.startsWith("/history") ? "page" : undefined}><History size={16} aria-hidden="true" /><span className="account-label">Lịch sử</span></Link>
    <div className="account-user-wrap" ref={root} {...hover}>
      <button type="button" className="account-btn account-user" aria-expanded={open} aria-controls="account-card" aria-haspopup="dialog" onClick={toggle}>
        <span className="account-avatar" aria-hidden="true">{initial(user.display_name)}</span>
        <span className="account-name">{user.display_name}</span>
        <ChevronDown size={14} className="account-caret" aria-hidden="true" />
      </button>
      {open && <UserCard name={user.display_name} onNavigate={() => setOpen(false)} />}
    </div>
    <button type="button" className="account-btn account-logout" onClick={() => void logout()} title="Đăng xuất"><LogOut size={16} aria-hidden="true" /><span className="account-label">Đăng xuất</span></button>
  </div>;

  async function dev(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try { await loginDev(name.trim() || "Người dùng thử"); setOpen(false); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  return <div className="account-menu" ref={root} {...hover}>
    <button type="button" className="account-login" aria-expanded={open} aria-controls="account-panel" onClick={() => { toggle(); dismissNudge(); }}>
      <LogIn size={16} aria-hidden="true" />Đăng nhập
    </button>
    {nudge && !open && <div className="account-nudge" role="status">
      <Sparkles size={16} aria-hidden="true" />
      <p><strong>Đăng nhập để mở thêm tính năng</strong>Hỏi trợ lý AI về hợp đồng và lưu lịch sử kiểm tra.</p>
      <button type="button" aria-label="Ẩn gợi ý đăng nhập" onClick={dismissNudge}><X size={14} aria-hidden="true" /></button>
    </div>}
    {open && <div id="account-panel" className="account-panel" role="dialog" aria-label="Đăng nhập">
      <p className="account-panel-title">Đăng nhập để dùng thêm tính năng</p>
      <ul className="account-benefits">{LOGIN_BENEFITS.map(({ icon: Icon, text }) => <li key={text}><Icon size={16} aria-hidden="true" />{text}</li>)}</ul>
      <p className="account-muted">Không đăng nhập bạn vẫn tải lên, kiểm tra số liệu và xem đầy đủ kết quả.</p>
      {(loginError || error) && <p className="account-error" role="alert">{error || loginError}</p>}
      {state.google_enabled && <a className="account-google" href={googleLoginUrl(returnTo)}>
        <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/><path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>
        Tiếp tục với Google
      </a>}
      {state.dev_login_enabled && <form className="account-dev" onSubmit={dev}>
        <label htmlFor="dev-name" className="account-muted">Đăng nhập thử (chỉ khi phát triển)</label>
        <div><input id="dev-name" value={name} maxLength={40} onChange={e => setName(e.target.value)} />
          <button type="submit" disabled={busy}>Đăng nhập thử</button></div>
      </form>}
      {!state.google_enabled && !state.dev_login_enabled && <p className="account-muted">Máy chủ này chưa bật đăng nhập.</p>}
      <p className="account-muted">Chỉ lưu khi bạn bấm "Lưu vào lịch sử": báo cáo và số liệu đã che thông tin cá nhân, không lưu ảnh, tự xóa sau {state.retention_days} ngày.</p>
    </div>}
  </div>;
}
