import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Archive, CheckCircle2 } from "lucide-react";
import { googleLoginUrl, saveHistory, type HistoryItem } from "../../api/account";
import { useAuth } from "../../auth/AuthProvider";
import { errorMessage } from "../../i18n/errors";

// Lưu lịch sử là lựa chọn chủ động, có đồng ý riêng (ADR 0004 §2.2). Khách không thấy checkbox
// mà thấy lời mời đăng nhập; không đăng nhập vẫn dùng đủ báo cáo và chatbot.
export default function SaveToHistory({ sessionId }: { sessionId: string }) {
  const { state, loginDev } = useAuth();
  const location = useLocation();
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<HistoryItem>();
  const [error, setError] = useState("");
  if (!state) return null;
  const days = state.retention_days;

  async function save() {
    setBusy(true); setError("");
    try { setSaved(await saveHistory(sessionId)); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  return <section className="panel save-history" aria-labelledby="save-history-title">
    <h2 id="save-history-title"><Archive size={20} aria-hidden="true" />Lưu vào lịch sử</h2>
    {saved ? <p className="save-history-done" role="status"><CheckCircle2 size={18} aria-hidden="true" />
      Đã lưu "{saved.title}". Tự xóa vào {new Date(saved.expires_at).toLocaleDateString("vi-VN")}. <Link to={`/history/${saved.id}`}>Xem trong Lịch sử</Link></p>
    : !state.user ? <>
      <p className="muted">Đăng nhập để lưu báo cáo này và xem lại, hỏi tiếp trợ lý sau khi phiên tạm hết hạn. Không đăng nhập thì dữ liệu tự xóa theo phiên như bình thường.</p>
      <div className="actions">
        {state.google_enabled && <a className="button primary" href={googleLoginUrl(location.pathname)}>Đăng nhập bằng Google để lưu</a>}
        {state.dev_login_enabled && <button type="button" onClick={() => void loginDev("Người dùng thử").catch(err => setError(errorMessage(err)))}>Đăng nhập thử (dev)</button>}
        {!state.google_enabled && !state.dev_login_enabled && <span className="muted">Máy chủ này chưa bật đăng nhập.</span>}
      </div>
    </> : <>
      <label className="consent-line"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />
        <span>Tôi đồng ý lưu <strong>báo cáo, số liệu đã xác nhận và các điều khoản đã che thông tin cá nhân</strong> (không lưu ảnh hợp đồng, nội dung được mã hóa) trong <strong>{days} ngày</strong>. Tôi có thể xóa bản ghi hoặc cả tài khoản bất cứ lúc nào.</span></label>
      <div className="actions"><button className="primary" disabled={!consent || busy} onClick={() => void save()}>{busy ? "Đang lưu…" : "Lưu vào lịch sử"}</button></div>
    </>}
    {error && <p className="error" role="alert">{error}</p>}
  </section>;
}
