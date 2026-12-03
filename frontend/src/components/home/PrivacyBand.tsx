import { ArrowDown, Check } from "lucide-react";
import { vi } from "../../i18n/vi";
import { BRAND_LOGO_SRC } from "../common/BrandLogo";
import { HOW_IMAGES } from "./HowItWorks";
import s from "./home.module.css";

// Luồng dữ liệu, dùng chung bộ ảnh minh họa với phần Cách hoạt động.
export default function PrivacyBand({ ttlMin }: { ttlMin: number }) {
  const flow = vi.home.flow(ttlMin);
  // Ảnh minh họa phủ kín ô; logo (tỉ lệ 3:1) phải hiển thị trọn, không bị cắt.
  const images = [{ src: HOW_IMAGES[0], logo: false }, { src: HOW_IMAGES[1], logo: false }, { src: BRAND_LOGO_SRC, logo: true }];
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
            <div className={s.flowBox}><img className={`${s.flowImage} ${images[i].logo ? s.flowLogo : ""}`} src={images[i].src} alt="" width={80} height={72} loading="lazy" /><div><strong>{f.title}</strong><span>{f.note}</span></div></div>
          </div>)}
        </div>
      </div>
    </div>
  </section>;
}
