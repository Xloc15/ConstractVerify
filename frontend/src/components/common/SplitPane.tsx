import { useEffect, useState, type ReactNode } from "react";
import { ui } from "../../i18n/intake";

export default function SplitPane({ document, children }: { document: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  useEffect(() => { const show = () => { setOpen(true); requestAnimationFrame(() => window.document.querySelector(".source-pane")?.scrollIntoView({block:"start", behavior:"smooth"})); }; window.addEventListener("show-contract-source", show); return () => window.removeEventListener("show-contract-source", show); }, []);
  return <><button className="source-toggle" aria-expanded={open} onClick={() => setOpen(v => !v)}>{open ? ui.closeSource : ui.showSource}</button>
    <div className="split-pane"><aside className={open ? "source-pane open" : "source-pane"}>{document}</aside><div className="confirm-content">{children}</div></div></>;
}
