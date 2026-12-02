import { FileSearch, ShieldCheck, AlertTriangle, CircleHelp, ArrowLeft, ArrowRight } from "lucide-react";
import { errorMessage } from "../i18n/errors";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, apiRequest } from "../api/client";
import type { Snapshot } from "../api/intake";
import type { components } from "../api/types.gen";
import ReportObservations from "../components/common/ReportObservations";
import ContractChat from "../components/report/ContractChat";
import AppShell from "../components/common/AppShell";
import { reviewText } from "../i18n/review";

type Report = components["schemas"]["Report"];
const verdicts: Record<Report["verdict"], string> = {
  safe: "An toàn theo dữ liệu đã kiểm tra", caution: "Cần cân nhắc",
  high_risk: "Rủi ro cao", insufficient: "Chưa đủ căn cứ",
};
const kinds: Record<string, string> = {
  legal_risk: "Rủi ro pháp lý", unfavorable: "Điều khoản bất lợi",
  unfavorable_clause: "Điều khoản bất lợi",
  fraud_signal: "Dấu hiệu cần cảnh giác", insufficient_basis: "Chưa đủ căn cứ",
};
const money = (n: number) => `${n.toLocaleString("vi-VN")} đ`;
const percent = (n: string | null) => n === null ? "Chưa tính được" : `${(Number(n) * 100).toLocaleString("vi-VN", { maximumFractionDigits: 2 })}%/năm`;
const meaningful = (text: string | null | undefined) => (text?.match(/\p{L}/gu)?.length ?? 0) >= 3;
const safeUrl = (url: string) => /^https?:\/\//i.test(url);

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
        if (!initial.confirmed && initial.classification?.scope !== "out_of_scope")
          throw new ApiError("REPORT_NOT_READY", "Hãy xác nhận số liệu trước khi xem báo cáo.");
        const result = await apiRequest<Report>(`${base}/report${request.retry ? "/retry" : ""}`,
          { ...options, method: request.retry ? "POST" : "GET" });
        // Another tab can change confirmations while report calculation is running.
        const latest = await apiRequest<Snapshot>(`${base}/extraction`, options);
        const expected = latest.classification?.scope === "out_of_scope"
          ? latest.classification.input_hash : latest.confirmed?.hash;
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
  const incomplete = report && ["error", "timeout", "pending"].includes(report.branch_status.clause_analysis);
  const reviewStatus = report && report.branch_status.clause_analysis !== "ok"
    ? report.branch_status.clause_analysis : report?.clause_review?.status;
  const expired = error instanceof ApiError && ["SESSION_EXPIRED", "SESSION_NOT_FOUND"].includes(error.code);
  const VerdictIcon = report?.verdict === "safe" ? ShieldCheck : report?.verdict === "insufficient" ? CircleHelp : AlertTriangle;
  return <AppShell step={3}><div className="report-workspace">
    <div className="page-heading"><p className="eyebrow">HỒ SƠ VAY · BÁO CÁO RÀ SOÁT</p><h1>Kết quả kiểm tra hợp đồng</h1><p className="muted">Từ số liệu đã xác nhận đến những điều cần làm rõ.</p></div>
    {busy && <section className="panel report-loading" role="status"><FileSearch size={32} aria-hidden="true" /><div><h2>Đang tổng hợp và kiểm tra kết quả…</h2><p>Đối chiếu phiên bản số liệu, kết quả tính lãi và rà soát điều khoản. Kết quả chỉ hiển thị sau khi kiểm tra phiên bản.</p></div></section>}
    {error && <section className="error" role="alert"><p>{errorMessage(error)}</p>
      {!expired && <button disabled={busy} onClick={() => setRequest(r => ({ serial: r.serial + 1, retry: false }))}>Tải lại báo cáo</button>}
      <Link to="/upload">Tải hợp đồng mới</Link>
    </section>}
    {report && <>
      <div className="report-overview"><section className={`panel verdict-panel verdict-${report.verdict}`} aria-label="Kết luận tổng">
        <span className="eyebrow">KẾT LUẬN THEO PHẠM VI ĐÃ KIỂM TRA</span><VerdictIcon size={28} aria-hidden="true" /><h2>{verdicts[report.verdict]}</h2><p>{report.headline}</p>
        {incomplete && <div className="notice"><p>Phân tích điều khoản chưa hoàn tất. Kết quả hiện tại chưa bao phủ toàn bộ hồ sơ.</p>
          <button disabled={busy} onClick={() => setRequest(r => ({ serial: r.serial + 1, retry: true }))}>Thử lại phân tích điều khoản</button>
        </div>}
        {!report.numbers && report.branch_status.clause_analysis !== "skipped" && <p>{reviewText.missingMoney}</p>}
      </section><section className="panel review-scope" aria-label={reviewText.heading}>
        <h2>{reviewText.heading}</h2>
        <p>{reviewStatus ? reviewText.states[reviewStatus] : reviewText.legacy}</p>
        {report.clause_review && <>
          <p>{reviewText.coverage(report.clause_review.reviewed_clauses ?? 0, report.clause_review.total_clauses ?? 0)}</p>
          {!!report.clause_review.source_pages?.length && <details><summary>Trang đã thu nhận và gửi phân tích</summary>
            <p>Thu nhận: {report.clause_review.pages_read?.join(", ") || "chưa rõ"}. Gửi phân tích: {report.clause_review.pages_sent?.join(", ") || "chưa rõ"}. Model báo đã xem các trang: {report.clause_review.pages_reviewed?.join(", ") || "chưa rõ"}.</p>
            <p>Các số này không chứng minh đã hiểu đúng hoặc phát hiện hết vấn đề pháp lý.</p>
            <ul>{report.clause_review.source_pages.map(p => <li key={p.page}>Trang {p.page}: {p.method === "pdf_text" ? "lớp chữ PDF đạt kiểm tra kỹ thuật" : p.method === "vision" ? "Vision đọc ảnh; cần đối chiếu nguồn" : "Bản đọc ảnh cũ"}; {p.characters} ký tự; {p.clause_ids?.length ?? 0} đoạn.
              {!!p.article_labels?.length && <> Tiêu đề Điều đọc được: {p.article_labels.join(", ")}.</>}
              {!!p.quality_issues?.length && <> Cần đối chiếu nguồn: {p.quality_issues.map(code => reviewText.sourceIssues[code] || code).join("; ")}.</>}
            </li>)}</ul></details>}
          {report.clause_review.scope_needs_verification && <p>{reviewText.unknownScope}</p>}
          {report.clause_review.evidence_needs_review && <p className="notice">{reviewText.uncertain}</p>}
        </>}
      </section></div>
      {report.numbers && <dl className="metrics-grid" aria-label="Số liệu khoản vay">
        <div className="metric-card"><dt>Tiền thực nhận</dt><dd>{money(report.numbers.amount_received)}</dd><span>Số tiền bạn nhận khi giải ngân</span></div>
        <div className="metric-card"><dt>Tổng tiền trả theo dữ liệu đã xác nhận</dt><dd>{money(report.numbers.total_paid)}</dd><span>Theo lịch thanh toán đã xác nhận</span></div>
        <div className="metric-card"><dt>Lãi suất dùng để đối chiếu</dt><dd className={`rate-value rate-${report.numbers.rate_zone}`}>{percent(report.numbers.legal_rate)}</dd><span>Đọc cùng phạm vi áp dụng phía trên</span></div>
        {report.numbers.show_multiple && report.numbers.cap_multiple !== null && <div className="metric-card"><dt>Tỷ lệ so với ngưỡng đối chiếu</dt><dd>{Number(report.numbers.cap_multiple).toLocaleString("vi-VN", { maximumFractionDigits: 2 })} lần</dd><span>Theo phạm vi và ngưỡng đối chiếu</span></div>}
      </dl>}
      <div className="report-topic-grid">
      <section className="panel findings-panel"><div className="section-heading"><h2>Các điểm cần chú ý</h2><span className="count-tag">{report.findings.length} phát hiện</span></div>
        {!report.findings.length && <p>Chưa ghi nhận phát hiện trong phần dữ liệu đã kiểm tra. Hãy đọc kết luận tổng và tình trạng phân tích ở trên.</p>}
        <div className="finding-grid">{report.findings.map(f => <article className="money-card" key={f.id}>
          <h3>{f.title}</h3><p>{kinds[f.type] ?? f.type}</p><p>{f.impact}</p>
          <details><summary>Xem giải thích, điều khoản và căn cứ</summary>
            <p>{f.explanation}</p>{f.calc_text && <p>{f.calc_text}</p>}
            {f.quote && meaningful(f.quote.text) && <blockquote><p>{f.quote.text}</p><cite>Trang {f.quote.page}{f.quote.clause_label ? ` · ${f.quote.clause_label}` : ""}</cite></blockquote>}
            <ul>{f.citations.map(c => <li key={c.chunk_id}>{safeUrl(c.url) ? <a href={c.url} target="_blank" rel="noopener noreferrer">{c.label}</a> : c.label}</li>)}</ul>
            {!!f.questions_for_lender.length && <ul>{f.questions_for_lender.map((q, i) => <li key={i}>{q}</li>)}</ul>}
          </details>
        </article>)}</div>
      </section>
      {!!report.observations?.length && <ReportObservations notes={report.observations}/>}
      <div className="report-supplementary">{report.breakdown && <details className="panel breakdown-panel" open><summary>Dòng tiền và các khoản chi phí</summary><div className="table-scroll" tabIndex={0} role="region" aria-label="Bảng dòng tiền">
        <table><thead><tr><th>Ngày</th><th>Nội dung</th><th>Số tiền</th></tr></thead><tbody>{report.breakdown.cashflows.map((f, i) => <tr key={i}><td>{f.date}</td><td>{f.label}</td><td>{money(f.amount)}</td></tr>)}</tbody></table></div>
        <p>Dấu âm/dương theo chiều dòng tiền của bên cho vay.</p>
        <ul>{report.breakdown.cost_items.map((c, i) => <li key={i}>{c.label}: {money(c.amount_total)} — {c.reason}</li>)}</ul>
      </details>}
      <div className="report-side-notes">{!!report.questions_for_lender.length && <section className="panel"><h2>Câu hỏi dành cho bên cho vay</h2><ul>{report.questions_for_lender.map((q, i) => <li key={i}>{q}</li>)}</ul></section>}
      {!!report.glossary.length && <details className="panel"><summary>Giải thích thuật ngữ</summary><dl>{report.glossary.map(g => <div key={g.term}><dt>{g.term}</dt><dd>{g.meaning}{g.example && <p>{g.example}</p>}</dd></div>)}</dl></details>}
      </div></div></div>
      <ContractChat sessionId={sessionId} report={report} />
      <p className="notice report-disclaimer">{report.disclaimer}</p>
    </>}
    <nav className="actions report-actions" aria-label="Hành động báo cáo"><Link to={`${base}/confirm`}><ArrowLeft size={16} aria-hidden="true" />Quay lại xác nhận số liệu</Link><Link to="/upload">Kiểm tra hợp đồng mới<ArrowRight size={16} aria-hidden="true" /></Link></nav>
    {!confirmDelete ? <button onClick={() => setConfirmDelete(true)}>Xóa dữ liệu phiên này</button> : <section className="panel"><p>Xóa toàn bộ ảnh và kết quả của phiên này?</p><button disabled={deleting} onClick={() => void erase()}>Đồng ý xóa</button><button disabled={deleting} onClick={() => setConfirmDelete(false)}>Hủy</button></section>}
  </div></AppShell>;
}
