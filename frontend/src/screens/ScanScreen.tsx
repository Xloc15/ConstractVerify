import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { scan, type LenderKind } from "../api/intake";
import IntakeLayout from "../components/common/IntakeLayout";
import LenderKindSelect from "../components/scan/LenderKindSelect";
import PageList from "../components/scan/PageList";
import { vi } from "../i18n/vi";

export default function ScanScreen() {
  const [files, setFiles] = useState<File[]>([]);
  const [lender, setLender] = useState<LenderKind>("unknown");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [qualityWarning, setQualityWarning] = useState(false);
  const controller = useRef<AbortController>();
  const navigate = useNavigate();
  useEffect(() => () => controller.current?.abort(), []);
  function add(selected: FileList | null) {
    const next = [...files, ...Array.from(selected ?? [])];
    if (next.length > 5 || next.reduce((sum, file) => sum + file.size, 0) > 10 * 1024 * 1024) {
      setError(vi.scan.limits); return;
    }
    setFiles(next); setError("");
  }
  async function start() {
    setBusy(true); setError(""); controller.current = new AbortController();
    try {
      const result = await scan(files, lender, controller.current.signal, pages => setQualityWarning(pages.page_quality?.some(q => q.warnings.length > 0) ?? false));
      navigate(`/sessions/${result.session_id}/confirm`);
    } catch (err) {
      if (!(err instanceof DOMException && err.name === "AbortError")) setError(err instanceof Error ? err.message : vi.scan.failed);
    } finally { setBusy(false); }
  }
  return <IntakeLayout step={1}><section className="panel"><h1>{vi.scan.heading}</h1><p className="muted">{vi.scan.help}</p>
    <fieldset disabled={busy} className="stack"><label>{vi.scan.camera}<input type="file" accept="image/*" capture="environment" onChange={e => { add(e.target.files); e.target.value = ""; }} /></label>
      <label>{vi.scan.choose}<input type="file" accept="image/jpeg,image/png,image/heic,image/heif,application/pdf,.heic,.heif" multiple onChange={e => { add(e.target.files); e.target.value = ""; }} /></label>
      <PageList files={files} onChange={setFiles} /><LenderKindSelect value={lender} onChange={setLender} />
      <label><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />{vi.scan.consent}</label>
    </fieldset>
    {error && <div role="alert" className="error">{error}</div>}
    {qualityWarning && <div className="notice" role="status">{vi.scan.glare}</div>}
    <div className="actions"><button className="primary" disabled={busy || !files.length || !consent} onClick={start}>{busy ? vi.scan.reading : vi.scan.start}</button>
      {busy && <button onClick={() => controller.current?.abort()}>{vi.scan.cancel}</button>}</div>
    <p className="muted">{vi.scan.sessionNotice}</p>
  </section></IntakeLayout>;
}
