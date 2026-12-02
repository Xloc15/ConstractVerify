import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, House } from "lucide-react";
import { historyDetail, type HistoryDetail } from "../api/account";
import { useAuth } from "../auth/AuthProvider";
import AppShell from "../components/common/AppShell";
import ChatBubble from "../components/report/ChatBubble";
import ReportBody from "../components/report/ReportBody";
import { errorMessage } from "../i18n/errors";

// Xem lại một hợp đồng đã lưu + hỏi tiếp trợ lý (ADR 0004 bước 4–5). Báo cáo là bản đã lưu, không
// tính lại: quy tắc mới hơn không âm thầm đổi kết luận của bản ghi cũ.
export default function HistoryDetailScreen() {
  const { analysisId = "" } = useParams();
  const { state } = useAuth();
  const [detail, setDetail] = useState<HistoryDetail>();
  const [error, setError] = useState("");
  const user = state?.user;

  useEffect(() => {
    if (!user) return;
    const c = new AbortController();
    historyDetail(analysisId, c.signal).then(setDetail).catch(err => { if (!c.signal.aborted) setError(errorMessage(err)); });
    return () => c.abort();
  }, [analysisId, user]);

  return <AppShell step={0}><div className="report-workspace">
    <div className="page-heading"><p className="eyebrow">LỊCH SỬ · BÁO CÁO ĐÃ LƯU</p>
      <h1>{detail?.item.title ?? "Hợp đồng đã lưu"}</h1>
      {detail && <p className="muted">Lưu ngày {new Date(detail.item.created_at).toLocaleDateString("vi-VN")} · tự xóa vào {new Date(detail.item.expires_at).toLocaleDateString("vi-VN")}. Đây là báo cáo tại thời điểm lưu.</p>}</div>
    {state && !user && <p className="notice">Hãy đăng nhập để xem bản ghi này.</p>}
    {error && <section className="error" role="alert"><p>{error}</p><Link to="/history">Về danh sách lịch sử</Link></section>}
    {user && !detail && !error && <p className="muted" role="status">Đang tải báo cáo…</p>}
    {detail && <>
      <ReportBody report={detail.report} />
      <ChatBubble chatPath={`/history/${encodeURIComponent(analysisId)}/chat`} report={detail.report} saved />
    </>}
    <nav className="actions report-actions" aria-label="Điều hướng"><Link to="/history"><ArrowLeft size={16} aria-hidden="true" />Về danh sách lịch sử</Link><Link to="/" className="home-button"><House size={16} aria-hidden="true" />Về trang chủ</Link></nav>
  </div></AppShell>;
}
