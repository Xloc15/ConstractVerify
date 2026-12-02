import { ArrowRight, HandCoins, Home, Lock } from "lucide-react";
import { forwardRef } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import s from "./home.module.css";

// Ảnh minh họa do người dùng cung cấp; không phải báo cáo hoặc kết quả phân tích.
const HomeHero = forwardRef<HTMLAnchorElement, { ttlMin: number }>(function HomeHero({ ttlMin }, ctaRef) {
  return <section className={s.hero} aria-labelledby="home-title">
    <div className={`${s.container} ${s.heroGrid}`}>
      <div className={s.heroCopy}>
      <p className={s.eyebrow}>{vi.home.eyebrow}</p>
      <h1 id="home-title" className={s.heroTitle}>{vi.home.title}</h1>
      <p className={s.heroSub}>{vi.home.subtitle}</p>
      <ul className={s.supported} aria-label="Loại hợp đồng hỗ trợ">{vi.home.supported.map((label, i) => {
        const Icon = i === 0 ? HandCoins : Home;
        return <li key={label}><Icon size={16} strokeWidth={1.75} aria-hidden />{label}</li>;
      })}</ul>
      <div className={s.heroActions}>
        <Link ref={ctaRef} to="/upload" className={`${s.btn} ${s.lg} ${s.primary}`}>
          {vi.home.start}<ArrowRight size={16} strokeWidth={1.75} aria-hidden />
        </Link>
      </div>
      <div className={s.trust}>
        <Lock size={14} strokeWidth={1.75} aria-hidden />
        <ul className={s.trustList}>{vi.home.trust(ttlMin).map(t => <li key={t}>{t}</li>)}</ul>
      </div>
      </div>
      <figure className={s.heroVisual}>
        <div className={s.heroImageFrame}>
          <img className={s.heroImage} src="/images/contract-handshake.jpg" width={735} height={546}
            alt="Hai người bắt tay bên bản hợp đồng trên bàn" decoding="async" />
        </div>
        <figcaption className={s.heroCaption}>
          <span className={s.heroCaptionLine} aria-hidden="true" />
          Hiểu rõ thỏa thuận trước mỗi quyết định.
        </figcaption>
      </figure>
    </div>
  </section>;
});
export default HomeHero;
