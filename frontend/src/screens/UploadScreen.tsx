import { useEffect, useRef, useState, type DragEvent } from "react";
import { Upload, FileText, Calculator, ScanText, ShieldCheck, ArrowRight } from "lucide-react";
import AnalysisProgress from "../components/upload/AnalysisProgress";
import { errorMessage } from "../i18n/errors";
import { ApiError } from "../api/client";
import { useNavigate } from "react-router-dom";
import { ACCEPT, checkFile, DEFAULT_LIMITS, limitProblem, loadLimits, type Limits } from "../api/config";
import { retryExtraction, scan, type ContractType, type LenderKind } from "../api/intake";
import IntakeLayout from "../components/common/IntakeLayout";
import LenderTypePicker from "../components/upload/LenderTypePicker";
import ContractTypePicker from "../components/upload/ContractTypePicker";
import type { PreparedUpload } from "../upload/prepare";
import PageList from "../components/upload/PageList";
import { useProgress } from "../upload/useProgress";
import { ui } from "../i18n/intake";
import { vi } from "../i18n/vi";

// Nội dung giới thiệu đổi theo loại hợp đồng đang chọn, để hợp đồng thuê không hiện chữ "vay".
const COPY = {
  loan: {
    eyebrow: "HỢP ĐỒNG VAY · KIỂM TRA TRƯỚC KHI KÝ",
    lead: "Đọc rõ điều khoản. Hiểu đúng chi phí vay. Quyết định có căn cứ.",
    asideEyebrow: "TỪ HỢP ĐỒNG VAY ĐẾN QUYẾT ĐỊNH",
    benefits: [
      { icon: ScanText, title: "Dữ liệu có nguồn", text: "Khoản vay, phí và lịch trả đi kèm câu trích để bạn kiểm tra." },
      { icon: Calculator, title: "Chi phí vay thực tế", text: "Tính từ dòng tiền đã xác nhận, kể cả khoản khấu trừ." },
      { icon: ShieldCheck, title: "Điều khoản cần chú ý", text: "Rà soát theo quy định về vay dân sự, nêu rõ căn cứ và giới hạn." },
      { icon: FileText, title: "Giải thích dễ đối chiếu", text: "Kết luận, lý do và câu hỏi nên làm rõ với bên cho vay." },
    ],
    tip: "Bạn luôn được kiểm tra và sửa dữ liệu trước khi nhận kết quả. Mẫu chưa điền vẫn được đọc, nhưng có thể chưa đủ số liệu tính lãi.",
  },
  rental_housing: {
    eyebrow: "HỢP ĐỒNG THUÊ NHÀ Ở · KIỂM TRA TRƯỚC KHI KÝ",
    lead: "Đọc rõ điều khoản. Biết trước tiền cọc, tiền thuê và quyền của bạn.",
    asideEyebrow: "TỪ HỢP ĐỒNG THUÊ ĐẾN QUYẾT ĐỊNH",
    benefits: [
      { icon: ScanText, title: "Dữ liệu có nguồn", text: "Tiền thuê, tiền cọc, thời hạn và số ngày báo trước kèm câu trích gốc." },
      { icon: Calculator, title: "Tiền cần chuẩn bị", text: "Cọc bằng mấy tháng tiền thuê, tổng tiền cần có khi nhận nhà." },
      { icon: ShieldCheck, title: "Điều khoản cần chú ý", text: "Mất cọc, tăng giá, lấy lại nhà trước hạn — đối chiếu Luật Nhà ở và BLDS." },
      { icon: FileText, title: "Giải thích dễ đối chiếu", text: "Kết luận, lý do và câu hỏi nên làm rõ với bên cho thuê." },
    ],
    tip: "Bạn luôn được kiểm tra và sửa dữ liệu trước khi nhận kết quả. Mục hợp đồng không ghi có thể để trống.",
  },
} as const;

// Desktop upload workspace, Design.md §9.1. No camera or Word input.
export default function UploadScreen() {
  const [files, setFiles] = useState<File[]>([]);
  const [lender, setLender] = useState<LenderKind | null>(null);
  const [contractType, setContractType] = useState<ContractType>("loan");
  const rental = contractType === "rental_housing";
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [uploaded, setUploaded] = useState<Awaited<ReturnType<typeof scan>>>();
  const [prepared, setPrepared] = useState<PreparedUpload>();
  const [qualityWarning, setQualityWarning] = useState(false);
  const [limits, setLimits] = useState<Limits>({ ...DEFAULT_LIMITS });
  const controller = useRef<AbortController>();
  const navigate = useNavigate();
  const stage = uploaded ? 2 : prepared ? 1 : 0;
  // Hỏi tiến độ thật trong lúc chờ đọc (bước lâu nhất), để người dùng thấy hệ thống còn chạy.
  const progress = useProgress(uploaded?.session_id, busy && stage === 2);
  useEffect(() => { loadLimits().then(setLimits); return () => controller.current?.abort(); }, []);

  function limitMessage(next: File[]): string {
    const problem = limitProblem(next, limits);
    if (!problem) return "";
    return problem.kind === "files"
      ? vi.upload.tooManyFiles(problem.count, limits.max_pages)
      : vi.upload.tooLarge(problem.bytes, limits.max_upload_mb, problem.oversized);
  }

  function add(selected: FileList | File[] | null) {
    const incoming = Array.from(selected ?? []);
    const word = incoming.filter(f => checkFile(f) === "word").map(f => f.name);
    const other = incoming.filter(f => checkFile(f) === "type").map(f => f.name);
    const accepted = incoming.filter(f => checkFile(f) === "ok");
    const messages = [
      word.length ? vi.upload.wordNotSupported(word.join(", ")) : "",
      other.length ? vi.upload.invalidType(other.join(", ")) : "",
    ].filter(Boolean);
    const next = [...files, ...accepted];
    const problem = limitMessage(next);
    if (problem) {
      messages.push(problem);
    } else if (accepted.length) {
      setFiles(next); setPrepared(undefined); setUploaded(undefined); setQualityWarning(false);
    }
    setError(messages.join(" "));
  }

  function onDrop(e: DragEvent) {
    e.preventDefault(); setDragging(false);
    if (!busy) add(e.dataTransfer.files);
  }

  async function start() {
    if ((!lender && !rental) || busy || !consent || !files.length) return;
    const kind: LenderKind = rental ? "unknown" : lender!;
    setBusy(true); setError(""); controller.current = new AbortController();
    try {
      const result = uploaded ? await retryExtraction(uploaded.session_id, kind, controller.current.signal, contractType) : await scan(files, kind, controller.current.signal, pages => { setUploaded(pages); setQualityWarning(pages.page_quality?.some(q => q.warnings.length > 0) ?? false); }, setPrepared, contractType);
      navigate(`/sessions/${result.session_id}/confirm`);
    } catch (err) {
      if (err instanceof ApiError && ["SESSION_EXPIRED", "SESSION_NOT_FOUND"].includes(err.code)) {
        setUploaded(undefined); setPrepared(undefined); setQualityWarning(false);
      }
      if (!(err instanceof DOMException && err.name === "AbortError")) setError(errorMessage(err));
    } finally { setBusy(false); }
  }

  // Lý do tắt nút, xét theo thứ tự (Design.md §9.1 "Panel thiết lập phân tích").
  const blockReason = !files.length ? vi.upload.needFile : !lender && !rental ? vi.upload.needLender : !consent ? vi.upload.needConsent : "";

  const bytes = files.reduce((sum, file) => sum + file.size, 0);
  const copy = COPY[contractType];
  return <IntakeLayout step={1}>
    <div className="page-heading"><p className="eyebrow">{copy.eyebrow}</p><h1>{vi.upload.heading}</h1><p className="muted">{copy.lead}</p></div>
    <div className="upload-workspace">
      <section className="panel upload-panel" aria-label="Tài liệu và thiết lập" onDragOver={e => { e.preventDefault(); if (!busy) setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={onDrop}>
        <fieldset disabled={busy} className="stack">
          <label className={`dropzone ${dragging ? "active" : ""} ${files.length ? "has-files" : ""}`}>
            <Upload size={36} strokeWidth={1.5} aria-hidden="true" />
            <strong>{dragging ? vi.upload.dropActive : vi.upload.drop}</strong>
            <span className="muted">JPG, PNG, HEIC hoặc PDF · Tối đa {limits.max_pages} trang / {limits.max_upload_mb} MB</span>
            <span className="file-trigger">{vi.upload.choose}<ArrowRight size={16} aria-hidden="true" /></span>
            <input className="drop-input" aria-label={vi.upload.choose} type="file" accept={ACCEPT} multiple onChange={e => { add(e.target.files); e.target.value = ""; }} />
          </label>
          {!!files.length && <div className="upload-files"><div className="section-heading"><h2>Tài liệu đã chọn</h2><span className="muted">{ui.capacity(files.length, bytes)}</span></div>
            <progress aria-label={vi.upload.limits(limits.max_pages, limits.max_upload_mb)} max={limits.max_upload_mb * 1024 * 1024} value={bytes} />
            <PageList files={files} onChange={next => {
              const problem = limitMessage(next);
              if (problem || next.some(f => checkFile(f) !== "ok")) setError(problem || vi.upload.limits(limits.max_pages, limits.max_upload_mb));
              else { setFiles(next); setPrepared(undefined); setError(""); setUploaded(undefined); setQualityWarning(false); }
            }} />
          </div>}
          <ContractTypePicker value={contractType} onChange={setContractType} />
          {!rental && <LenderTypePicker value={lender} onChange={setLender} />}
          <label className="consent-line"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} /><span>{vi.upload.consent}</span></label>
        </fieldset>
        {error && <div role="alert" className="error"><strong>Chưa thể tiếp tục</strong><p>{error}</p><p className="muted">{files.length ? "Các tệp đã chọn vẫn được giữ. " : ""}Kiểm tra thông báo rồi thử lại.</p></div>}
        {qualityWarning && <div className="notice" role="status">{vi.upload.glare}</div>}
        {!!uploaded?.page_quality?.length && <details className="quality-details"><summary>Chất lượng {uploaded.page_quality.length} trang đã tải</summary><ul>{uploaded.page_quality.map((q, i) => <li key={i}>{ui.page(i + 1)}: {q.is_blurry ? vi.confirm.low : q.warnings.length ? ui.glare : ui.clear}</li>)}</ul></details>}
        {prepared && <p className="muted preparation-note">{ui.compressed(prepared.originalBytes, prepared.preparedBytes)}{prepared.fallbackNames.length > 0 && ` ${ui.compressionFallback(prepared.fallbackNames.join(", "))}`}</p>}
        <div className="upload-actions"><div className="actions"><button className="primary" disabled={busy || !!blockReason} aria-describedby={blockReason ? "analyze-reason" : undefined} onClick={start}>{busy ? vi.upload.reading : vi.upload.start}{!busy && <ArrowRight size={17} aria-hidden="true" />}</button>
          {busy && <button onClick={() => controller.current?.abort()}>{vi.upload.cancel}</button>}</div>
          {blockReason && !busy && <p id="analyze-reason" className="muted">{blockReason}</p>}
          <p className="muted fine-print">{vi.upload.sessionNotice}</p>
        </div>
      </section>
      <aside className="upload-aside">
        {busy ? <div className="panel progress-panel"><AnalysisProgress stage={stage} progress={progress} /></div> : <section className="benefits-panel"><p className="eyebrow">{copy.asideEyebrow}</p><h2>Bạn nhận lại điều gì?</h2>
          <ul>{copy.benefits.map(({icon: Icon, title, text}) => <li key={title}><Icon size={21} strokeWidth={1.5} aria-hidden="true" /><div><h3>{title}</h3><p>{text}</p></div></li>)}</ul>
        </section>}
        <section className="panel upload-tips"><h3>Chuẩn bị một hồ sơ dễ đọc</h3><ol><li>Gửi đủ trang của cùng một hợp đồng.</li><li>Sắp đúng thứ tự; giữ rõ chữ, số tiền và ngày.</li><li>Với PDF gốc, tải trực tiếp để giữ chất lượng.</li></ol><p className="muted">{copy.tip}</p></section>
      </aside>
    </div>
  </IntakeLayout>;
}
