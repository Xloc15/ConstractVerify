import { useEffect, useRef, useState, type DragEvent } from "react";
import { ApiError } from "../api/client";
import { useNavigate } from "react-router-dom";
import { ACCEPT, checkFile, DEFAULT_LIMITS, loadLimits, type Limits } from "../api/config";
import { retryExtraction, scan, type LenderKind } from "../api/intake";
import IntakeLayout from "../components/common/IntakeLayout";
import LenderTypePicker from "../components/upload/LenderTypePicker";
import type { PreparedUpload } from "../upload/prepare";
import PageList from "../components/upload/PageList";
import { ui } from "../i18n/intake";
import { vi } from "../i18n/vi";

// Desktop upload workspace, Design.md §9.1. No camera or Word input.
export default function UploadScreen() {
  const [files, setFiles] = useState<File[]>([]);
  const [lender, setLender] = useState<LenderKind | null>(null);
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
      setFiles(next); setPrepared(undefined); setUploaded(undefined); setQualityWarning(false);
    }
    setError(messages.join(" "));
  }

  function onDrop(e: DragEvent) {
    e.preventDefault(); setDragging(false);
    if (!busy) add(e.dataTransfer.files);
  }

  async function start() {
    if (!lender || busy || !consent || !files.length) return;
    setBusy(true); setError(""); controller.current = new AbortController();
    try {
      const result = uploaded ? await retryExtraction(uploaded.session_id, lender, controller.current.signal) : await scan(files, lender, controller.current.signal, pages => { setUploaded(pages); setQualityWarning(pages.page_quality?.some(q => q.warnings.length > 0) ?? false); }, setPrepared);
      navigate(`/sessions/${result.session_id}/confirm`);
    } catch (err) {
      if (err instanceof ApiError && ["SESSION_EXPIRED", "SESSION_NOT_FOUND"].includes(err.code)) {
        setUploaded(undefined); setPrepared(undefined); setQualityWarning(false);
      }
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
      <p>{ui.capacity(files.length, files.reduce((n, f) => n + f.size, 0))}</p>
      <progress aria-label={vi.upload.limits(limits.max_pages, limits.max_upload_mb)} max={limits.max_upload_mb * 1024 * 1024} value={files.reduce((n, f) => n + f.size, 0)} />
      <PageList files={files} onChange={next => {
        if (next.reduce((n, f) => n + f.size, 0) > limits.max_upload_mb * 1024 * 1024 || next.some(f => checkFile(f) !== "ok")) setError(vi.upload.limits(limits.max_pages, limits.max_upload_mb));
        else { setFiles(next); setPrepared(undefined); setError(""); setUploaded(undefined); setQualityWarning(false); }
      }} /><LenderTypePicker value={lender} onChange={setLender} />
      <label><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />{vi.upload.consent}</label>
    </fieldset>
    {prepared && <p role="status">{ui.compressed(prepared.originalBytes, prepared.preparedBytes)}{prepared.fallbackNames.length > 0 && ` ${ui.compressionFallback(prepared.fallbackNames.join(", "))}`}</p>}
    {busy && <ol aria-live="polite">{ui.progress.map((step, i) => <li key={step} aria-current={i === (uploaded ? 1 : 0) ? "step" : undefined}>{step} — {i < (uploaded ? 1 : 0) ? "✓" : i === (uploaded ? 1 : 0) ? vi.upload.reading : "…"}</li>)}</ol>}
    {uploaded?.page_quality?.map((q, i) => <p key={i}>{ui.page(i + 1)}: {q.is_blurry ? vi.confirm.low : q.warnings.length ? ui.glare : ui.clear}</p>)}
    {error && <div role="alert" className="error">{error}</div>}
    {qualityWarning && <div className="notice" role="status">{vi.upload.glare}</div>}
    <div className="actions"><button className="primary" disabled={busy || !!blockReason} aria-describedby={blockReason ? "analyze-reason" : undefined} onClick={start}>{busy ? vi.upload.reading : vi.upload.start}</button>
    {busy && <button onClick={() => controller.current?.abort()}>{vi.upload.cancel}</button>}</div>
    {blockReason && !busy && <p id="analyze-reason" className="muted">{blockReason}</p>}
    <p className="muted">{vi.upload.sessionNotice}</p>
  </section></IntakeLayout>;
}
