import { useEffect, useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ACCEPT, checkFile, DEFAULT_LIMITS, loadLimits, type Limits } from "../api/config";
import { scan, type LenderKind } from "../api/intake";
import IntakeLayout from "../components/common/IntakeLayout";
import LenderKindSelect from "../components/upload/LenderKindSelect";
import PageList from "../components/upload/PageList";
import { vi } from "../i18n/vi";

// Màn Tải lên (Design.md §9.1, D1, D10, D13). Giao diện đầy đủ theo token sẽ dựng ở bước §13.6 #3;
// bản này đã đúng hành vi: tải tệp (chọn hoặc kéo thả), không dùng camera, không nhận Word.
export default function UploadScreen() {
  const [files, setFiles] = useState<File[]>([]);
  const [lender, setLender] = useState<LenderKind | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [qualityWarning, setQualityWarning] = useState(false);
  const [limits, setLimits] = useState<Limits>({ ...DEFAULT_LIMITS });
  const controller = useRef<AbortController>();
  const navigate = useNavigate();
  useEffect(() => { loadLimits().then(setLimits); return () => controller.current?.abort(); }, []);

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
    if (next.length > limits.max_pages || next.reduce((sum, f) => sum + f.size, 0) > limits.max_upload_mb * 1024 * 1024) {
      messages.push(vi.upload.limits(limits.max_pages, limits.max_upload_mb));
    } else if (accepted.length) {
      setFiles(next);
    }
    setError(messages.join(" "));
  }

  function onDrop(e: DragEvent) {
    e.preventDefault(); setDragging(false);
    if (!busy) add(e.dataTransfer.files);
  }

  async function start() {
    if (!lender) return;
    setBusy(true); setError(""); controller.current = new AbortController();
    try {
      const result = await scan(files, lender, controller.current.signal, pages => setQualityWarning(pages.page_quality?.some(q => q.warnings.length > 0) ?? false));
      navigate(`/sessions/${result.session_id}/confirm`);
    } catch (err) {
      if (!(err instanceof DOMException && err.name === "AbortError")) setError(err instanceof Error ? err.message : vi.upload.failed);
    } finally { setBusy(false); }
  }

  // Lý do tắt nút, xét theo thứ tự (Design.md §9.1 "Panel thiết lập phân tích").
  const blockReason = !files.length ? vi.upload.needFile : !lender ? vi.upload.needLender : !consent ? vi.upload.needConsent : "";

  return <IntakeLayout step={1}><section className="panel" onDragOver={e => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)} onDrop={onDrop}>
    <p className="muted">{vi.upload.eyebrow}</p>
    <h1>{vi.upload.heading}</h1><p className="muted">{vi.upload.help(limits.max_pages, limits.max_upload_mb)}</p>
    <fieldset disabled={busy} className="stack">
      <div className={dragging ? "dropzone active" : "dropzone"}>
        <p>{dragging ? vi.upload.dropActive : vi.upload.drop}</p>
        <label>{vi.upload.choose}<input type="file" accept={ACCEPT} multiple onChange={e => { add(e.target.files); e.target.value = ""; }} /></label>
      </div>
      <PageList files={files} onChange={setFiles} /><LenderKindSelect value={lender} onChange={setLender} />
      <label><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />{vi.upload.consent}</label>
    </fieldset>
    {error && <div role="alert" className="error">{error}</div>}
    {qualityWarning && <div className="notice" role="status">{vi.upload.glare}</div>}
    <div className="actions"><button className="primary" disabled={busy || !!blockReason} aria-describedby={blockReason ? "analyze-reason" : undefined} onClick={start}>{busy ? vi.upload.reading : vi.upload.start}</button>
      {busy && <button onClick={() => controller.current?.abort()}>{vi.upload.cancel}</button>}</div>
    {blockReason && !busy && <p id="analyze-reason" className="muted">{blockReason}</p>}
    <p className="muted">{vi.upload.sessionNotice}</p>
  </section></IntakeLayout>;
}
