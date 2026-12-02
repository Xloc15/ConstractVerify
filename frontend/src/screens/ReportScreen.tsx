import { FileSearch, ArrowLeft, ArrowRight, House } from "lucide-react";
import { errorMessage } from "../i18n/errors";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, apiRequest } from "../api/client";
import type { Snapshot } from "../api/intake";
import type { components } from "../api/types.gen";
import ChatBubble from "../components/report/ChatBubble";
import ReportBody from "../components/report/ReportBody";
import SaveToHistory from "../components/report/SaveToHistory";
import AppShell from "../components/common/AppShell";

type Report = components["schemas"]["Report"];

// Integration view: Report is the only source for verdicts, numbers and findings (ADR 0003).
// Lộc owns further report design; this view never calculates rates or legal conclusions.
export default function ReportScreen() {
  const { sessionId = "" } = useParams();
  const navigate = useNavigate();
  const [request, setRequest] = useState({ serial: 0, retry: false });
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState<Error>();
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const base = `/sessions/${encodeURIComponent(sessionId)}`;

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    setBusy(true); setReport(undefined); setError(undefined);
    async function load() {
      try {
        const initial = await apiRequest<Snapshot>(`${base}/extraction`, options);
        if (!initial.confirmed_hash && !initial.confirmed && initial.classification?.scope !== "out_of_scope")
          throw new ApiError("REPORT_NOT_READY", "Hãy xác nhận số liệu trước khi xem báo cáo.");
        const result = await apiRequest<Report>(`${base}/report${request.retry ? "/retry" : ""}`,
          { ...options, method: request.retry ? "POST" : "GET" });
        // Another tab can change confirmations while report calculation is running.
        const latest = await apiRequest<Snapshot>(`${base}/extraction`, options);
        const expected = latest.classification?.scope === "out_of_scope"
          ? latest.classification.input_hash : latest.confirmed_hash ?? latest.confirmed?.hash;
        if (!expected || result.input_hash !== expected)
          throw new ApiError("REPORT_STALE", "Số liệu đã thay đổi. Hãy tải lại báo cáo mới.");
        if (!controller.signal.aborted) setReport(result);
      } catch (err) {
        if (!controller.signal.aborted) setError(err instanceof Error ? err : new Error("Không tải được báo cáo."));
      } finally { if (!controller.signal.aborted) setBusy(false); }
    }
    void load();
    return () => controller.abort();
  }, [base, request]);

  async function erase() {
    setDeleting(true);
    try {
      await apiRequest<void>(base, { method: "DELETE" });
      navigate("/upload", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err : new Error("Không xóa được phiên."));
    } finally { setDeleting(false); }
  }
  const expired = error instanceof ApiError && ["SESSION_EXPIRED", "SESSION_NOT_FOUND"].includes(error.code);
  return <AppShell step={3}><div className="report-workspace">
    <div className="page-heading"><p className="eyebrow">{report?.contract_type === "rental_housing" ? "HỢP ĐỒNG THUÊ NHÀ Ở" : "HỒ SƠ VAY"} · BÁO CÁO RÀ SOÁT</p><h1>Kết quả kiểm tra hợp đồng</h1><p className="muted">Từ số liệu đã xác nhận đến những điều cần làm rõ.</p></div>
    {busy && <section className="panel report-loading" role="status"><FileSearch size={32} aria-hidden="true" /><div><h2>Đang tổng hợp và kiểm tra kết quả…</h2><p>Đối chiếu phiên bản số liệu, kết quả tính lãi và rà soát điều khoản. Kết quả chỉ hiển thị sau khi kiểm tra phiên bản.</p></div></section>}
    {error && <section className="error" role="alert"><p>{errorMessage(error)}</p>
      {!expired && <button disabled={busy} onClick={() => setRequest(r => ({ serial: r.serial + 1, retry: false }))}>Tải lại báo cáo</button>}
      <Link to="/upload">Tải hợp đồng mới</Link>
    </section>}
    {report && <>
      <ReportBody report={report} busy={busy} onRetry={() => setRequest(r => ({ serial: r.serial + 1, retry: true }))} />
      <SaveToHistory sessionId={sessionId} />
      <ChatBubble chatPath={`${base}/chat`} report={report} />
      <p className="notice report-disclaimer">{report.disclaimer}</p>
    </>}
    <nav className="actions report-actions" aria-label="Hành động báo cáo"><Link to={`${base}/confirm`}><ArrowLeft size={16} aria-hidden="true" />Quay lại xác nhận số liệu</Link><Link to="/" className="home-button"><House size={16} aria-hidden="true" />Về trang chủ</Link><Link to="/upload">Kiểm tra hợp đồng mới<ArrowRight size={16} aria-hidden="true" /></Link></nav>
    {!confirmDelete ? <button onClick={() => setConfirmDelete(true)}>Xóa dữ liệu phiên này</button> : <section className="panel"><p>Xóa toàn bộ ảnh và kết quả của phiên này?</p><button disabled={deleting} onClick={() => void erase()}>Đồng ý xóa</button><button disabled={deleting} onClick={() => setConfirmDelete(false)}>Hủy</button></section>}
  </div></AppShell>;
}
