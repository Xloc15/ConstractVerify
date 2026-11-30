import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, apiRequest } from "../api/client";
import type { Snapshot } from "../api/intake";
import type { components } from "../api/types.gen";
import AppShell from "../components/common/AppShell";

type Report = components["schemas"]["Report"];
const verdicts: Record<Report["verdict"], string> = {
  safe: "An toàn theo dữ liệu đã kiểm tra", caution: "Cần cân nhắc",
  high_risk: "Rủi ro cao", insufficient: "Chưa đủ căn cứ",
};
const kinds: Record<string, string> = {
  legal_risk: "Rủi ro pháp lý", unfavorable_clause: "Điều khoản bất lợi",
  fraud_signal: "Dấu hiệu cần cảnh giác", insufficient_basis: "Chưa đủ căn cứ",
};
const money = (n: number) => `${n.toLocaleString("vi-VN")} đ`;
const percent = (n: string | null) => n === null ? "Chưa tính được" : `${(Number(n) * 100).toLocaleString("vi-VN", { maximumFractionDigits: 2 })}%/năm`;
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
  const expired = error instanceof ApiError && ["SESSION_EXPIRED", "SESSION_NOT_FOUND"].includes(error.code);
  return <AppShell step={3}>
    <h1>Kết quả kiểm tra hợp đồng</h1>
    {busy && <p role="status">Đang tổng hợp và kiểm tra kết quả…</p>}
    {error && <section className="error" role="alert"><p>{error.message}</p>
      {!expired && <button disabled={busy} onClick={() => setRequest(r => ({ serial: r.serial + 1, retry: false }))}>Tải lại báo cáo</button>}
      <Link to="/upload">Tải hợp đồng mới</Link>
    </section>}
    {report && <>
      <section className="panel" aria-label="Kết luận tổng">
        <h2>{verdicts[report.verdict]}</h2><p>{report.headline}</p>
        {incomplete && <div className="notice"><p>Phân tích điều khoản chưa hoàn tất. Kết quả hiện tại chưa bao phủ toàn bộ hồ sơ.</p>
          <button disabled={busy} onClick={() => setRequest(r => ({ serial: r.serial + 1, retry: true }))}>Thử lại phân tích điều khoản</button>
        </div>}
        {report.numbers && <dl>
          <dt>Tiền thực nhận</dt><dd>{money(report.numbers.amount_received)}</dd>
          <dt>Tổng tiền trả theo dữ liệu đã xác nhận</dt><dd>{money(report.numbers.total_paid)}</dd>
          <dt>Lãi suất dùng để đối chiếu</dt><dd>{percent(report.numbers.legal_rate)}</dd>
          {report.numbers.show_multiple && report.numbers.cap_multiple !== null && <><dt>Tỷ lệ so với ngưỡng đối chiếu</dt><dd>{Number(report.numbers.cap_multiple).toLocaleString("vi-VN", { maximumFractionDigits: 2 })} lần</dd></>}
        </dl>}
      </section>
      <section className="panel"><h2>Các điểm cần chú ý</h2>
        {!report.findings.length && <p>Chưa ghi nhận phát hiện trong phần dữ liệu đã kiểm tra. Hãy đọc kết luận tổng và tình trạng phân tích ở trên.</p>}
        {report.findings.map(f => <article className="money-card" key={f.id}>
          <h3>{f.title}</h3><p>{kinds[f.type] ?? f.type}</p><p>{f.impact}</p>
          <details><summary>Xem giải thích, điều khoản và căn cứ</summary>
            <p>{f.explanation}</p>{f.calc_text && <p>{f.calc_text}</p>}
            {f.quote && <blockquote><p>{f.quote.text}</p><cite>Trang {f.quote.page}{f.quote.clause_label ? ` · ${f.quote.clause_label}` : ""}</cite></blockquote>}
            <ul>{f.citations.map(c => <li key={c.chunk_id}>{safeUrl(c.url) ? <a href={c.url} target="_blank" rel="noopener noreferrer">{c.label}</a> : c.label}</li>)}</ul>
            {!!f.questions_for_lender.length && <ul>{f.questions_for_lender.map((q, i) => <li key={i}>{q}</li>)}</ul>}
          </details>
        </article>)}
      </section>
      {report.breakdown && <details className="panel"><summary>Dòng tiền và các khoản chi phí</summary>
        <table><thead><tr><th>Ngày</th><th>Nội dung</th><th>Số tiền</th></tr></thead><tbody>{report.breakdown.cashflows.map((f, i) => <tr key={i}><td>{f.date}</td><td>{f.label}</td><td>{money(f.amount)}</td></tr>)}</tbody></table>
        <p>Dấu âm/dương theo chiều dòng tiền của bên cho vay.</p>
        <ul>{report.breakdown.cost_items.map((c, i) => <li key={i}>{c.label}: {money(c.amount_total)} — {c.reason}</li>)}</ul>
      </details>}
      {!!report.questions_for_lender.length && <section className="panel"><h2>Câu hỏi dành cho bên cho vay</h2><ul>{report.questions_for_lender.map((q, i) => <li key={i}>{q}</li>)}</ul></section>}
      {!!report.glossary.length && <details className="panel"><summary>Giải thích thuật ngữ</summary><dl>{report.glossary.map(g => <div key={g.term}><dt>{g.term}</dt><dd>{g.meaning}{g.example && <p>{g.example}</p>}</dd></div>)}</dl></details>}
      <p className="notice">{report.disclaimer}</p>
    </>}
    <div className="actions"><Link to={`${base}/confirm`}>Quay lại xác nhận số liệu</Link><Link to="/upload">Kiểm tra hợp đồng mới</Link></div>
    {!confirmDelete ? <button onClick={() => setConfirmDelete(true)}>Xóa dữ liệu phiên này</button> : <section className="panel"><p>Xóa toàn bộ ảnh và kết quả của phiên này?</p><button disabled={deleting} onClick={() => void erase()}>Đồng ý xóa</button><button disabled={deleting} onClick={() => setConfirmDelete(false)}>Hủy</button></section>}
  </AppShell>;
}
