import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, History, Trash2 } from "lucide-react";
import { deleteAccount, deleteHistory, googleLoginUrl, listHistory, type HistoryItem } from "../api/account";
import { useAuth } from "../auth/AuthProvider";
import AppShell from "../components/common/AppShell";
import { errorMessage } from "../i18n/errors";
import { VERDICT_LABEL } from "../i18n/history";

const date = (iso: string) => new Date(iso).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });
const daysLeft = (iso: string) => Math.max(0, Math.ceil((Date.parse(iso) - Date.now()) / 86400000));

// Danh sách hợp đồng đã lưu (ADR 0004 bước 4). Chỉ chủ tài khoản thấy; tự xóa sau thời hạn lưu.
export default function HistoryScreen() {
  const { state, refresh } = useAuth();
  const navigate = useNavigate();
  const [items, setItems] = useState<HistoryItem[] | null>(null);
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState<string | null>(null);
  const [confirmAccount, setConfirmAccount] = useState(false);
  const user = state?.user;

  useEffect(() => {
    if (!user) return;
    const c = new AbortController();
    listHistory(c.signal).then(r => setItems(r.items ?? [])).catch(err => { if (!c.signal.aborted) setError(errorMessage(err)); });
    return () => c.abort();
  }, [user]);

  async function remove(id: string) {
    setError("");
    try { await deleteHistory(id); setItems(list => (list ?? []).filter(i => i.id !== id)); }
    catch (err) { setError(errorMessage(err)); }
    finally { setConfirming(null); }
  }

  async function removeAccount() {
    try { await deleteAccount(); await refresh(); navigate("/", { replace: true }); }
    catch (err) { setError(errorMessage(err)); setConfirmAccount(false); }
  }

  return <AppShell step={0}><div className="history-workspace">
    <div className="page-heading history-heading"><p className="eyebrow">TÀI KHOẢN · LỊCH SỬ</p><h1>Hợp đồng đã lưu</h1>
      <p className="muted">Xem lại báo cáo và hỏi tiếp trợ lý về từng hợp đồng. Bản ghi tự xóa sau {state?.retention_days ?? 90} ngày; ảnh hợp đồng không được lưu.</p></div>
    {state && !user && <section className="panel history-empty">
      <History size={32} aria-hidden="true" /><h2>Đăng nhập để xem lịch sử</h2>
      <p className="muted">Lịch sử chỉ có khi bạn đăng nhập và chủ động bấm "Lưu vào lịch sử" ở màn Báo cáo.</p>
      {state.google_enabled && <a className="button primary" href={googleLoginUrl("/history")}>Đăng nhập bằng Google</a>}
      {!state.google_enabled && <p className="muted">Dùng nút "Đăng nhập" ở góc trên.</p>}
    </section>}
    {error && <p className="error" role="alert">{error}</p>}
    {user && items === null && !error && <p className="muted" role="status">Đang tải lịch sử…</p>}
    {user && items?.length === 0 && <section className="panel history-empty"><History size={32} aria-hidden="true" />
      <h2>Chưa có hợp đồng nào được lưu</h2><p className="muted">Sau khi kiểm tra một hợp đồng, bấm "Lưu vào lịch sử" ở cuối màn Báo cáo.</p>
      <Link className="button primary" to="/upload">Kiểm tra hợp đồng<ArrowRight size={16} aria-hidden="true" /></Link></section>}
    {!!items?.length && <ul className="history-list">{items.map(item => <li key={item.id} className={`history-row verdict-${item.verdict}`}>
      <div><h3><Link to={`/history/${item.id}`}>{item.title}</Link></h3>
        <p className="muted">Lưu ngày {date(item.created_at)} · {VERDICT_LABEL[item.verdict]} · tự xóa sau {daysLeft(item.expires_at)} ngày</p></div>
      <div className="history-actions">{confirming === item.id ? <>
        <span className="muted">Xóa hẳn bản ghi và hội thoại?</span>
        <button onClick={() => void remove(item.id)}>Xóa</button><button onClick={() => setConfirming(null)}>Hủy</button>
      </> : <>
        <Link className="button" to={`/history/${item.id}`}>Mở</Link>
        <button aria-label={`Xóa ${item.title}`} onClick={() => setConfirming(item.id)}><Trash2 size={16} aria-hidden="true" /></button>
      </>}</div>
    </li>)}</ul>}
    {user && <section className="panel danger-zone"><h2>Xóa tài khoản</h2>
      <p>Xóa ngay tài khoản và toàn bộ hợp đồng, hội thoại đã lưu. Không khôi phục được.</p>
      {confirmAccount ? <div className="actions"><button className="danger" onClick={() => void removeAccount()}>Tôi chắc chắn, xóa tài khoản</button><button onClick={() => setConfirmAccount(false)}>Hủy</button></div>
        : <button className="danger" onClick={() => setConfirmAccount(true)}>Xóa tài khoản và dữ liệu</button>}
    </section>}
  </div></AppShell>;
}
