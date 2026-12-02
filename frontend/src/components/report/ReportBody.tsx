import { AlertTriangle, BookOpen, Bot, Calculator, CircleHelp, ExternalLink, FileSearch, Lightbulb, MessageCircleQuestion, Scale, ShieldAlert, ShieldCheck, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";
import { askAssistant } from "./chatEvents";
import type { components } from "../../api/types.gen";
import { reviewText } from "../../i18n/review";
import ReportObservations from "../common/ReportObservations";

export type Report = components["schemas"]["Report"];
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

type Rental = NonNullable<Report["rental"]>;
const day = (iso: string) => new Date(iso + "T00:00:00").toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });

// Số liệu chính của hợp đồng thuê nhà (ADR 0005): code tính từ số liệu đã xác nhận.
function RentalMetrics({ rental: r }: { rental: Rental }) {
  return <dl className="metrics-grid" aria-label="Số liệu hợp đồng thuê">
    {r.monthly_rent != null && <div className="metric-card"><dt>Tiền thuê mỗi tháng</dt><dd>{money(r.monthly_rent)}</dd>
      <span>{r.payment_cycle_months ? `Trả ${r.payment_cycle_months} tháng một lần` : "Theo hợp đồng"}</span></div>}
    {r.deposit != null && <div className="metric-card"><dt>Tiền đặt cọc</dt><dd>{money(r.deposit)}</dd>
      <span>{r.deposit_months ? `Bằng ${Number(r.deposit_months).toLocaleString("vi-VN")} tháng tiền thuê` : "—"}</span></div>}
    {r.upfront_total != null && <div className="metric-card"><dt>Cần chuẩn bị khi nhận nhà</dt><dd>{money(r.upfront_total)}</dd>
      <span>Tiền cọc + tiền thuê kỳ đầu</span></div>}
    <div className="metric-card"><dt>Thời hạn thuê</dt><dd>{r.term_months ? `${r.term_months} tháng` : "Không ghi"}</dd>
      <span>{r.start_date ? `Từ ${day(r.start_date)}${r.end_date ? ` đến ${day(r.end_date)}` : ""}` : "Chưa rõ ngày bắt đầu"}</span></div>
    <div className="metric-card"><dt>Báo trước khi chấm dứt</dt><dd>{r.tenant_notice_days != null ? `${r.tenant_notice_days} ngày` : "Không ghi"}</dd>
      <span>Bạn báo trước · chủ nhà: {r.landlord_notice_days != null ? `${r.landlord_notice_days} ngày` : "không ghi"}</span></div>
    <div className="metric-card"><dt>Hoàn cọc sau khi trả nhà</dt><dd>{r.deposit_refund_days != null ? `${r.deposit_refund_days} ngày` : "Không ghi"}</dd>
      <span>Thời hạn bên cho thuê trả lại cọc</span></div>
  </dl>;
}

type Finding = Report["findings"][number];
type Citation = Finding["citations"][number];
const KIND_ICON: Record<string, typeof AlertTriangle> = { fraud_signal: ShieldAlert, legal_risk: Scale, unfavorable: AlertTriangle, unfavorable_clause: AlertTriangle, insufficient_basis: CircleHelp };

/** Một căn cứ pháp luật: tên điều, nội dung lấy từ kho tri thức và đường dẫn tới văn bản gốc. */
function LegalBasis({ c }: { c: Citation }) {
  return <li className="legal-basis">
    <div className="legal-basis-head"><Scale size={15} aria-hidden="true" />
      {safeUrl(c.url) ? <a href={c.url} target="_blank" rel="noopener noreferrer">{c.label}</a> : <strong>{c.label}</strong>}
      {c.title && <span className="muted">· {c.title}</span>}
    </div>
    {c.excerpt && <div className="legal-excerpt"><span className={`excerpt-kind ${c.verbatim ? "verbatim" : ""}`}>{c.verbatim ? "Nguyên văn" : "Tóm tắt nội dung"}</span><p>{c.excerpt}</p></div>}
    {safeUrl(c.url) && <a className="legal-open" href={c.url} target="_blank" rel="noopener noreferrer" aria-label={`Mở văn bản gốc của ${c.label}`}><ExternalLink size={13} aria-hidden="true" />Mở văn bản gốc</a>}
  </li>;
}

/** Thẻ một điểm cần lưu ý: tóm tắt → vì sao AI cảnh báo (câu gốc, cách tính, căn cứ) → nên hỏi gì. */
function FindingCard({ f, open }: { f: Finding; open: boolean }) {
  const Icon = KIND_ICON[f.type] ?? AlertTriangle;
  const quotes = (f.quotes?.length ? f.quotes : f.quote ? [f.quote] : []).filter(q => meaningful(q.text));
  return <article className={`finding-card kind-${f.type} severity-${f.severity ?? "medium"}`}>
    <header><span className="finding-kind"><Icon size={14} aria-hidden="true" />{kinds[f.type] ?? "Điểm cần lưu ý"}</span>
      <h3>{f.title}</h3><p className="finding-impact">{f.impact}</p></header>
    <details open={open}><summary><Lightbulb size={15} aria-hidden="true" />Vì sao hệ thống lưu ý điểm này? Xem giải thích, điều khoản và căn cứ</summary>
      <div className="xai-section"><h4><Sparkles size={14} aria-hidden="true" />Giải thích</h4><p>{f.explanation}</p></div>
      {quotes.length > 0 && <div className="xai-section"><h4><FileSearch size={14} aria-hidden="true" />Hợp đồng của bạn ghi</h4>
        {quotes.map((q, i) => <blockquote key={i}><p>{q.text}</p><cite>Trang {q.page}{q.clause_label ? ` · ${q.clause_label}` : ""}</cite></blockquote>)}</div>}
      {f.calc_text && <div className="xai-section"><h4><Calculator size={14} aria-hidden="true" />Cách tính</h4><p>{f.calc_text}</p></div>}
      {!!f.citations.length && <div className="xai-section"><h4><Scale size={14} aria-hidden="true" />Căn cứ pháp luật đã đối chiếu</h4>
        <ul className="legal-list">{f.citations.map(c => <LegalBasis key={c.chunk_id} c={c} />)}</ul></div>}
      {!!f.questions_for_lender.length && <div className="xai-section"><h4><MessageCircleQuestion size={14} aria-hidden="true" />Nên hỏi lại trước khi ký</h4>
        <ul>{f.questions_for_lender.map((q, i) => <li key={i}>{q}</li>)}</ul></div>}
      <button type="button" className="ask-link" onClick={() => askAssistant(`Giải thích giúp tôi điểm "${f.title}".`)}><Bot size={15} aria-hidden="true" />Hỏi trợ lý thêm về điểm này</button>
    </details>
  </article>;
}

/** Giải thích thuật ngữ + ô để người dùng hỏi trợ lý về thuật ngữ khác. */
function Glossary({ items }: { items: Report["glossary"] }) {
  const [term, setTerm] = useState("");
  function submit(e: FormEvent) {
    e.preventDefault();
    const t = term.trim();
    if (!t) return;
    askAssistant(`"${t}" trong hợp đồng này nghĩa là gì?`); setTerm("");
  }
  return <section className="panel glossary-panel" aria-labelledby="glossary-title">
    <h2 id="glossary-title"><BookOpen size={20} aria-hidden="true" />Giải thích thuật ngữ</h2>
    {items.length ? <dl>{items.map(g => <div key={g.term}><dt>{g.term}</dt><dd>{g.meaning}{g.example && <p>{g.example}</p>}
      <button type="button" className="ask-link" onClick={() => askAssistant(`"${g.term}" nghĩa là gì trong hợp đồng của tôi?`)}><Bot size={14} aria-hidden="true" />Hỏi thêm</button></dd></div>)}</dl>
      : <p className="muted">Báo cáo này chưa có thuật ngữ cần giải thích.</p>}
    <form className="glossary-ask" onSubmit={submit}>
      <label htmlFor="glossary-term">Còn thuật ngữ nào bạn chưa hiểu?</label>
      <div><input id="glossary-term" value={term} maxLength={120} placeholder="Ví dụ: tất toán, lãi phạt, đơn phương chấm dứt…" onChange={e => setTerm(e.target.value)} />
        <button type="submit" className="primary" disabled={!term.trim()}><Bot size={16} aria-hidden="true" />Hỏi trợ lý AI</button></div>
      <p className="muted">Trợ lý giải nghĩa dựa trên chính hợp đồng của bạn. Cần đăng nhập để dùng.</p>
    </form>
  </section>;
}

// Phần thân báo cáo, dùng chung cho màn Báo cáo của phiên và màn xem lại từ lịch sử.
// Report là nguồn duy nhất cho kết luận, con số, phát hiện (ADR 0003); không tự tính gì ở đây.
export default function ReportBody({ report, busy = false, onRetry }: { report: Report; busy?: boolean; onRetry?: () => void }) {
  const incomplete = ["error", "timeout", "pending"].includes(report.branch_status.clause_analysis);
  const reviewStatus = report.branch_status.clause_analysis !== "ok"
    ? report.branch_status.clause_analysis : report.clause_review?.status;
  const legalCount = new Set(report.findings.flatMap(f => f.citations.map(c => c.chunk_id))).size;
  const VerdictIcon = report.verdict === "safe" ? ShieldCheck : report.verdict === "insufficient" ? CircleHelp : AlertTriangle;
  return <>
      <div className="report-overview"><section className={`panel verdict-panel verdict-${report.verdict}`} aria-label="Kết luận tổng">
        <span className="eyebrow">KẾT LUẬN THEO PHẠM VI ĐÃ KIỂM TRA</span><VerdictIcon size={28} aria-hidden="true" /><h2>{verdicts[report.verdict]}</h2><p>{report.headline}</p>
        {incomplete && onRetry && <div className="notice"><p>Phân tích điều khoản chưa hoàn tất. Kết quả hiện tại chưa bao phủ toàn bộ hồ sơ.</p>
          <button disabled={busy} onClick={onRetry}>Thử lại phân tích điều khoản</button>
        </div>}
        {!report.numbers && !report.rental && report.branch_status.clause_analysis !== "skipped" && <p>{reviewText.missingMoney}</p>}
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
      {report.rental && <RentalMetrics rental={report.rental} />}
      {report.numbers && <dl className="metrics-grid" aria-label="Số liệu khoản vay">
        <div className="metric-card"><dt>Tiền thực nhận</dt><dd>{money(report.numbers.amount_received)}</dd><span>Số tiền bạn nhận khi giải ngân</span></div>
        <div className="metric-card"><dt>Tổng tiền trả theo dữ liệu đã xác nhận</dt><dd>{money(report.numbers.total_paid)}</dd><span>Theo lịch thanh toán đã xác nhận</span></div>
        <div className="metric-card"><dt>Lãi suất dùng để đối chiếu</dt><dd className={`rate-value rate-${report.numbers.rate_zone}`}>{percent(report.numbers.legal_rate)}</dd><span>Đọc cùng phạm vi áp dụng phía trên</span></div>
        {report.numbers.show_multiple && report.numbers.cap_multiple !== null && <div className="metric-card"><dt>Tỷ lệ so với ngưỡng đối chiếu</dt><dd>{Number(report.numbers.cap_multiple).toLocaleString("vi-VN", { maximumFractionDigits: 2 })} lần</dd><span>Theo phạm vi và ngưỡng đối chiếu</span></div>}
      </dl>}
      <section className="xai-strip" aria-label="Cách hệ thống đi đến kết luận">
        <h2><Sparkles size={18} aria-hidden="true" />Cách hệ thống đi đến kết luận</h2>
        <ol>
          <li><strong>Đọc hợp đồng</strong><span>{report.clause_review ? `${report.clause_review.reviewed_clauses ?? 0}/${report.clause_review.total_clauses ?? 0} đoạn văn bản đã xử lý` : "Từ ảnh/PDF bạn tải lên"}</span></li>
          <li><strong>Dùng số liệu bạn đã xác nhận</strong><span>{report.contract_type === "rental_housing" ? "Tiền thuê, tiền cọc, thời hạn do code tính" : "Lãi thực, tổng chi phí do code tính, không do AI đoán"}</span></li>
          <li><strong>Đối chiếu căn cứ pháp luật</strong><span>{legalCount} điều khoản luật được trích dẫn, có đường dẫn văn bản</span></li>
          <li><strong>Nêu điểm cần lưu ý</strong><span>{report.findings.length} điểm, mỗi điểm kèm câu gốc và lý do</span></li>
        </ol>
      </section>
      <div className="report-topic-grid">
      <section className="panel findings-panel focus-panel" aria-labelledby="findings-title"><div className="section-heading"><h2 id="findings-title"><AlertTriangle size={22} aria-hidden="true" />Các điểm cần lưu ý</h2><span className="count-tag">{report.findings.length} phát hiện</span></div>
        <p className="focus-lead">Đọc kỹ phần này trước khi ký. Mỗi điểm cho biết hợp đồng ghi gì, vì sao bất lợi và căn cứ để bạn tự kiểm chứng.</p>
        {!report.findings.length && <p>Chưa ghi nhận phát hiện trong phần dữ liệu đã kiểm tra. Hãy đọc kết luận tổng và tình trạng phân tích ở trên.</p>}
        <div className="finding-grid">{report.findings.map((f, i) => <FindingCard key={f.id} f={f} open={i === 0} />)}</div>
      </section>
      {!!report.observations?.length && <ReportObservations notes={report.observations}/>}
      <div className="report-supplementary">{report.breakdown && <details className="panel breakdown-panel" open><summary>Dòng tiền và các khoản chi phí</summary><div className="table-scroll" tabIndex={0} role="region" aria-label="Bảng dòng tiền">
        <table><thead><tr><th>Ngày</th><th>Nội dung</th><th>Số tiền</th></tr></thead><tbody>{report.breakdown.cashflows.map((f, i) => <tr key={i}><td>{f.date}</td><td>{f.label}</td><td>{money(f.amount)}</td></tr>)}</tbody></table></div>
        <p>Dấu âm/dương theo chiều dòng tiền của bên cho vay.</p>
        <ul>{report.breakdown.cost_items.map((c, i) => <li key={i}>{c.label}: {money(c.amount_total)} — {c.reason}</li>)}</ul>
      </details>}
      <div className="report-side-notes">{!!report.questions_for_lender.length && <section className="panel"><h2>{report.contract_type === "rental_housing" ? "Câu hỏi dành cho bên cho thuê" : "Câu hỏi dành cho bên cho vay"}</h2><ul>{report.questions_for_lender.map((q, i) => <li key={i}>{q}</li>)}</ul></section>}
      <Glossary items={report.glossary} />
      </div></div></div>
  </>;
}
