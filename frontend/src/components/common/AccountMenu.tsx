import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { History, LogIn, LogOut, UserRound } from "lucide-react";
import { googleLoginUrl } from "../../api/account";
import { useAuth } from "../../auth/AuthProvider";
import { errorMessage } from "../../i18n/errors";
import "./account.css";

// Đăng nhập là tùy chọn (ADR 0004): khách vẫn dùng đủ luồng phân tích; tài khoản chỉ để lưu lịch sử.
export default function AccountMenu() {
  const { state, loginError, loginDev, logout } = useAuth();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("Người dùng thử");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => { if (loginError) setOpen(true); }, [loginError]);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!panel.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);

  if (!state) return null;
  const returnTo = location.pathname + location.search;

  if (state.user) return <div className="account-menu">
    <Link to="/history" className="account-link"><History size={16} aria-hidden="true" />Lịch sử</Link>
    <span className="account-name" title="Tài khoản đang đăng nhập"><UserRound size={16} aria-hidden="true" />{state.user.display_name}</span>
    <button type="button" className="account-link" onClick={() => void logout()}><LogOut size={16} aria-hidden="true" />Đăng xuất</button>
  </div>;

  async function dev(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try { await loginDev(name.trim() || "Người dùng thử"); setOpen(false); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  return <div className="account-menu" ref={panel}>
    <button type="button" className="account-link" aria-expanded={open} aria-controls="account-panel" onClick={() => setOpen(o => !o)}>
      <LogIn size={16} aria-hidden="true" />Đăng nhập
    </button>
    {open && <div id="account-panel" className="account-panel" role="dialog" aria-label="Đăng nhập">
      <p className="account-panel-title">Lưu và xem lại các hợp đồng đã kiểm tra</p>
      <p className="account-muted">Không bắt buộc — bạn vẫn dùng đầy đủ tính năng khi không đăng nhập.</p>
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
