import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle } from "lucide-react";
import ProcessingOverlay from "../components/confirm/ProcessingOverlay";
import StatusBadge from "../components/common/StatusBadge";
import { confirmRental, rentalSnapshot, type RentalFieldSpec, type RentalSnapshot, type RentalValue } from "../api/rental";
import IntakeLayout from "../components/common/IntakeLayout";
import DocumentViewer from "../components/common/DocumentViewer";
import SplitPane from "../components/common/SplitPane";
import { errorMessage } from "../i18n/errors";

// Nhóm hiển thị (chỉ là cách trình bày; nhãn và kiểu trường do backend cấp qua field_specs).
const GROUPS: { title: string; paths: string[] }[] = [
  { title: "Tiền thuê và tiền cọc", paths: ["monthly_rent", "deposit", "payment_cycle_months", "property_kind"] },
  { title: "Thời hạn và chấm dứt", paths: ["start_date", "term_months", "tenant_notice_days", "landlord_notice_days", "deposit_refund_days"] },
  { title: "Điều khoản nên đọc kỹ", paths: ["deposit_forfeit_terms", "rent_increase_terms", "utilities_terms"] },
];
const STATUS = {
  found: { label: "Có trong hợp đồng", tone: "found", cls: "found" },
  ambiguous: { label: "Cần đối chiếu lại", tone: "review", cls: "ambiguous" },
  not_stated: { label: "Hợp đồng không ghi", tone: "missing", cls: "missing" },
} as const;
const TYPE_WARNING: Record<string, string> = {
  loan: "Văn bản có vẻ là hợp đồng vay tiền, không phải hợp đồng thuê nhà.",
  deposit_sale: "Văn bản có vẻ là hợp đồng đặt cọc/mua bán nhà đất — loại này chưa được hỗ trợ.",
};
const money = (n: number) => n.toLocaleString("vi-VN");
const UNIT: Record<string, string> = { tenant_notice_days: "ngày", landlord_notice_days: "ngày", deposit_refund_days: "ngày", term_months: "tháng", payment_cycle_months: "tháng" };

function Editor({ spec, value, onChange }: { spec: RentalFieldSpec; value: RentalValue; onChange: (v: RentalValue) => void }) {
  const id = `rental-${spec.path}`;
  if (spec.kind === "money") return <div className="rental-input"><input id={id} inputMode="numeric" aria-label={spec.label}
    value={typeof value === "number" ? money(value) : ""} placeholder="Chưa có"
    onChange={e => { const digits = e.target.value.replace(/\D/g, ""); onChange(digits ? Number(digits) : null); }} /><span>đồng</span></div>;
  if (spec.kind === "count") return <div className="rental-input"><input id={id} type="number" min={0} aria-label={spec.label}
    value={typeof value === "number" ? value : ""} placeholder="Chưa có"
    onChange={e => onChange(e.target.value === "" ? null : Math.max(0, Math.floor(Number(e.target.value))))} />{UNIT[spec.path] && <span>{UNIT[spec.path]}</span>}</div>;
  if (spec.kind === "date") return <input id={id} type="date" aria-label={spec.label} value={typeof value === "string" ? value : ""}
    onChange={e => onChange(e.target.value || null)} />;
  return <textarea id={id} rows={3} aria-label={spec.label} maxLength={2000} value={typeof value === "string" ? value : ""}
    placeholder="Hợp đồng không ghi" onChange={e => onChange(e.target.value || null)} />;
}

// Màn Kiểm tra số liệu cho hợp đồng thuê nhà ở (ADR 0005): mỗi giá trị kèm câu trích nguyên văn
// và trang nguồn; người dùng sửa nếu sai, đánh dấu đã đối chiếu rồi mới sang báo cáo.
export default function RentalConfirmScreen({ sessionId }: { sessionId: string }) {
  const navigate = useNavigate();
  const [data, setData] = useState<RentalSnapshot>();
  const [values, setValues] = useState<Record<string, RentalValue>>({});
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [page, setPage] = useState(1);
  const [done, setDone] = useState(false);

  useEffect(() => {
    let active = true; let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const snap = await rentalSnapshot(sessionId);
        if (!active) return;
        setData(snap);
        if (snap.extraction) {
          const start: Record<string, RentalValue> = {};
          for (const [path, f] of Object.entries(snap.extraction.fields)) start[path] = (snap.confirmed?.values?.[path] ?? f.value) as RentalValue;
          setValues(start);
        }
        if (snap.status === "extracting" || snap.status === "uploaded") timer = setTimeout(load, 1200);
      } catch (err) { if (active) setError(errorMessage(err)); }
    }
    void load();
    return () => { active = false; clearTimeout(timer); };
  }, [sessionId]);

  const fields = data?.extraction?.fields ?? {};
  const specs = useMemo(() => Object.fromEntries((data?.field_specs ?? []).map(s => [s.path, s])), [data]);
  const pages = (data?.page_urls ?? []).filter(url => url.startsWith(`/api/sessions/${encodeURIComponent(sessionId)}/`));
  const highlights = Object.entries(fields).flatMap(([path, f]) => f.evidence ? [{ id: `field-${path}`, page: f.evidence.page, label: specs[path]?.label ?? path }] : []);
  const missingRent = values.monthly_rent == null;
  const reason = busy ? "Đang lưu…" : missingRent ? "Hãy nhập tiền thuê mỗi tháng." : !reviewed ? "Đánh dấu đã đối chiếu với bản gốc." : "";
  const check = data?.extraction?.type_check;

  async function submit() {
    setBusy(true); setError("");
    try {
      await confirmRental(sessionId, values, data?.confirmed?.version ?? null);
      setDone(true); // lớp phủ xử lý tự chuyển sang màn Kết quả
    } catch (err) { setError(errorMessage(err)); setBusy(false); }
  }

  if (!data && !error) return <IntakeLayout step={2}><p className="muted" role="status">Đang tải dữ liệu hợp đồng…</p></IntakeLayout>;
  return <IntakeLayout step={2}><SplitPane document={<DocumentViewer pages={pages} highlights={highlights} activePage={page} onPageChange={setPage}
      onSelect={id => document.getElementById(id)?.scrollIntoView({ block: "center", behavior: "smooth" })} />}>
    <div className="rental-confirm">
      <div className="page-heading"><p className="eyebrow">HỢP ĐỒNG THUÊ NHÀ Ở · KIỂM TRA SỐ LIỆU</p><h1>Đối chiếu số liệu với bản gốc</h1>
        <p className="muted">Mỗi giá trị đi kèm câu trích nguyên văn. Sửa nếu sai; để trống nếu hợp đồng không ghi.</p></div>
      {check && !check.matches_choice && <div className="notice rental-type-warning" role="alert"><AlertTriangle size={18} aria-hidden="true" />
        <div><strong>{TYPE_WARNING[check.detected] ?? "Chưa chắc đây là hợp đồng thuê nhà."}</strong>
          <p>Từ khóa nhận ra: {check.keywords.join(", ") || "không rõ"}. <Link to="/upload">Chọn lại loại hợp đồng</Link></p></div></div>}
      {error && <p className="error" role="alert">{error}</p>}
      {data?.status === "failed" && <p className="error" role="alert">Chưa đọc được hợp đồng. <Link to="/upload">Thử lại</Link></p>}
      {GROUPS.map(group => <section key={group.title} className="panel rental-group"><h2>{group.title}</h2>
        {group.paths.filter(p => specs[p]).map(path => {
          const spec = specs[path]; const f = fields[path]; const st = STATUS[f?.status ?? "not_stated"];
          const edited = f && values[path] !== f.value;
          // Xanh: đã có trong hợp đồng hoặc bạn đã điền lại; đỏ nhạt: còn cần bạn kiểm tra.
          const settled = edited || f?.status === "found";
          return <div key={path} id={`field-${path}`} className={`rental-field status-${st.cls} ${settled ? "is-confirmed" : "is-pending"}`} tabIndex={-1}
            onFocus={() => { if (f?.evidence) setPage(f.evidence.page); }}>
            <div className="rental-field-head"><label htmlFor={`rental-${path}`}>{spec.label}{spec.required && " *"}</label>
              <StatusBadge tone={edited ? "derived" : st.tone} label={edited ? "Bạn đã sửa" : st.label} /></div>
            <Editor spec={spec} value={values[path] ?? null} onChange={v => { setValues(cur => ({ ...cur, [path]: v })); setReviewed(false); }} />
            {f?.note && <p className="rental-note">{f.note}</p>}
            {f?.evidence?.quote && spec.kind !== "text" && <blockquote className="rental-quote"><p>{f.evidence.quote}</p></blockquote>}
          </div>;
        })}
      </section>)}
      <section className="panel rental-submit">
        <label className="consent-line"><input type="checkbox" checked={reviewed} onChange={e => setReviewed(e.target.checked)} />
          <span>Tôi đã đối chiếu các số liệu trên với bản gốc hợp đồng.</span></label>
        <div className="actions"><button className="primary" disabled={!!reason} aria-describedby={reason ? "rental-reason" : undefined} onClick={() => void submit()}>
          {busy ? "Đang lưu…" : "Xác nhận và xem báo cáo"}</button></div>
        {reason && <p id="rental-reason" className="muted">{reason}</p>}
      </section>
      {(busy || done) && <ProcessingOverlay done={done} onDone={() => navigate(`/sessions/${encodeURIComponent(sessionId)}/report`)} />}
    </div>
  </SplitPane></IntakeLayout>;
}
