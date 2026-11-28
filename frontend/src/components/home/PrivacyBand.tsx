import { ArrowDown, Check } from "lucide-react";
import { vi } from "../../i18n/vi";
import s from "./home.module.css";

// Design.md §9.4 PrivacyBand. Sơ đồ đường đi của tệp dựng bằng khối theo token, không dùng ảnh minh họa.
export default function PrivacyBand({ ttlMin }: { ttlMin: number }) {
  const flow = vi.home.flow(ttlMin);
  return <section id="privacy" className={s.section} aria-labelledby="privacy-title">
    <div className={s.container}>
      <div className={`${s.card} ${s.privacy}`}>
        <div>
          <h2 id="privacy-title" className={s.h2}>{vi.home.privacyTitle}</h2>
          <ul className={s.privacyList}>{vi.home.privacy(ttlMin).map(t =>
            <li key={t}><Check size={16} strokeWidth={1.75} aria-hidden />{t}</li>)}</ul>
        </div>
        <div className={s.flow} role="img" aria-label={flow.map(f => `${f.title}: ${f.note}`).join(". ")}>
          {flow.map((f, i) => <div key={f.title} style={{ display: "contents" }}>
            {i > 0 && <ArrowDown className={s.flowArrow} size={16} strokeWidth={1.75} aria-hidden />}
            <div className={s.flowBox}><strong>{f.title}</strong><span>{f.note}</span></div>
          </div>)}
        </div>
      </div>
    </div>
  </section>;
}
