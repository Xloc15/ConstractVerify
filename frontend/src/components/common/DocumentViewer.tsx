import { useEffect, useState } from "react";
import { ui } from "../../i18n/intake";

export type PageHighlight = { id: string; page: number; label: string };
export default function DocumentViewer({ pages, highlights = [], activePage = 1, onPageChange, onSelect }: {
  pages: string[]; highlights?: PageHighlight[]; activePage?: number;
  onPageChange: (page: number) => void; onSelect?: (id: string) => void;
}) {
  const [zoom, setZoom] = useState(1);
  const [failed, setFailed] = useState(false);
  const current = Math.max(1, Math.min(activePage, pages.length || 1));
  useEffect(() => setFailed(false), [current, pages[current - 1]]);
  return <section className="document-viewer" aria-label={ui.source}>
    <div className="actions"><h2>{ui.source}</h2><button onClick={() => setZoom(v => Math.max(.5, v - .25))} aria-label={ui.zoomOut}>−</button><span>{Math.round(zoom * 100)}%</span><button onClick={() => setZoom(v => Math.min(3, v + .25))} aria-label={ui.zoomIn}>+</button></div>
    <nav className="page-tabs" aria-label={ui.source}>{pages.map((_, i) => <button key={i} aria-current={current === i + 1 ? "page" : undefined} onClick={() => { setFailed(false); onPageChange(i + 1); }}>{ui.page(i + 1)}</button>)}</nav>
    {failed && <p role="alert">Không tải được ảnh gốc. <button onClick={() => { setFailed(false); }}>Thử lại</button></p>}<div className="document-scroll">{pages.length && !failed ? <img key={`${current}-${failed}`} onError={() => setFailed(true)} onLoad={() => setFailed(false)} className={highlights.some(h => h.page === current) ? "highlighted-page" : ""} style={{ width: `${zoom * 100}%`, maxWidth: "none" }} src={pages[current - 1]} alt={ui.page(current)} /> : <p>{ui.empty}</p>}</div>
    <div className="page-highlights">{highlights.filter(h => h.page === current).map(h => <button key={h.id} onClick={() => onSelect?.(h.id)}>{h.label}</button>)}</div>
  </section>;
}
