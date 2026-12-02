import type { components } from "../../api/types.gen";
import { FileSearch } from "lucide-react";
import { reviewText } from "../../i18n/review";
type Note = components["schemas"]["ReportObservation"];
const meaningful = (s: string | null | undefined) => (s?.match(/\p{L}/gu)?.length ?? 0) >= 3;
const owner = (s: string | null | undefined) => s === "lender" ? "Bên cho vay" : s === "borrower" ? "Bên đi vay" : "Chưa xác định chủ thể";
function Item({ o }: { o: Note }) {
  return <article className="money-card observation-card"><h3>{o.subject || reviewText.kinds[o.kind] || o.kind}</h3>
    {o.owner && <p>{owner(o.owner)}{o.block ? ` · ${o.block}` : ""}</p>}
    <p>{o.explanation}</p>{o.impact && <p><strong>Ảnh hưởng: </strong>{o.impact}</p>}
    {!!o.questions?.length && <ul>{o.questions.map((q,i) => <li key={i}>{q}</li>)}</ul>}
    <details><summary>{reviewText.evidence}</summary>{o.evidence.filter(e => meaningful(e.quote)).map((e,i) =>
      <blockquote key={i}><p>{e.quote}</p><cite>Trang {e.page} · {e.clause_id}</cite></blockquote>)}
      {!!o.applicability?.length && <><h4>{reviewText.applicability}</h4>{o.applicability.filter(e => meaningful(e.quote)).map((e,i) =>
        <blockquote key={i}><p>{e.quote}</p><cite>Trang {e.page} · {e.clause_id}</cite></blockquote>)}</>}
    </details>
    {!!o.legal_context?.length && <details><summary>Nguồn tra cứu — cần duyệt phạm vi áp dụng</summary>{o.legal_context.map((s,i) => <div key={i}>
      <p>{/^https?:\/\//i.test(s.url) ? <a href={s.url} target="_blank" rel="noopener noreferrer">{s.label}</a> : s.label}</p>
      <p>{s.summary}</p><p>{s.applicability}</p>
      {s.retrieved_at && <p>Đã truy xuất: {s.retrieved_at}. Điều khoản: {s.articles?.join(", ")}. Chưa duyệt áp dụng cho hợp đồng này.</p>}
      {<p>{s.retrieval_status === "retrieved_official_text_checked" ? "Đã đối chiếu điều khoản nguồn; cần xác minh phạm vi và thời điểm áp dụng." : "Đã có đường dẫn nguồn; nội dung điều khoản vẫn cần kiểm chứng đầy đủ."}</p>}
    </div>)}</details>}
  </article>;
}
export default function ReportObservations({ notes }: { notes: Note[] }) {
  const valid=notes.filter(n => n.evidence.some(e => meaningful(e.quote)));
  const missing=valid.filter(n => ["template_blank","missing_term"].includes(n.kind));
  const concerns=valid.filter(n => !["template_blank","missing_term"].includes(n.kind));
  const groups=new Map<string,Note[]>();
  for (const n of missing) {
    const title=n.group === "parties" ? `Thông tin các bên · ${owner(n.owner)}` : n.group === "payment" ? "Thông tin thanh toán" : "Dữ liệu và điều kiện khoản vay";
    groups.set(title,[...(groups.get(title) ?? []),n]);
  }
  if (!valid.length) return null;
  return <section className="panel observations-panel focus-panel" aria-labelledby="observations-title">
    <div className="section-heading"><h2 id="observations-title"><FileSearch size={22} aria-hidden="true" />{reviewText.observations}</h2><span className="count-tag">{valid.length} mục</span></div>
    <p className="focus-lead">Đây là những gì hệ thống đã đọc được trong hợp đồng và chỗ còn mơ hồ — mỗi mục kèm đoạn nguồn để bạn tự đối chiếu.</p><p className="muted">{reviewText.limited}</p>
    <div className="observation-grid">{concerns.map((n,i) => <Item key={i} o={n}/>)}</div>
    {Array.from(groups,([title,items]) => <details key={title}><summary>{title} · {items.length} mục cần bổ sung</summary>
      <p>Các mục chưa điền là thông tin cần hoàn thiện, không đồng nghĩa vi phạm pháp luật.</p>
      {items.map((n,i) => <Item key={i} o={n}/>)}</details>)}
  </section>;
}
