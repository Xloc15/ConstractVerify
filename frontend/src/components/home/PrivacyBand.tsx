import { ArrowDown, Check } from "lucide-react";
import { vi } from "../../i18n/vi";
import { HOW_IMAGES } from "./HowItWorks";
import s from "./home.module.css";

// Luồng dữ liệu, dùng chung bộ ảnh minh họa với phần Cách hoạt động.
export default function PrivacyBand({ ttlMin }: { ttlMin: number }) {
  const flow = vi.home.flow(ttlMin);
  const images = [HOW_IMAGES[0], HOW_IMAGES[1], "/brand/logocvfy.jpg"];
  return <section id="privacy" className={s.section} aria-labelledby="privacy-title">
    <div className={s.container}>
      <div className={`${s.card} ${s.privacy}`}>
        <div>
          <h2 id="privacy-title" className={s.h2}>{vi.home.privacyTitle}</h2>
          <ul className={s.privacyList}>{vi.home.privacy(ttlMin).map(t =>
            <li key={t}><Check size={16} strokeWidth={1.75} aria-hidden />{t}</li>)}</ul>
        </div>
        <div className={s.flow} aria-label="Luồng dữ liệu hợp đồng">
          {flow.map((f, i) => <div key={f.title} style={{ display: "contents" }}>
            {i > 0 && <ArrowDown className={s.flowArrow} size={16} strokeWidth={1.75} aria-hidden />}
            <div className={s.flowBox}><img className={s.flowImage} src={images[i]} alt="" width={80} height={72} loading="lazy" /><div><strong>{f.title}</strong><span>{f.note}</span></div></div>
          </div>)}
        </div>
      </div>
    </div>
  </section>;
}
