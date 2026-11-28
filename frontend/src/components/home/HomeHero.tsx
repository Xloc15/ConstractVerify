import { ArrowRight, Lock } from "lucide-react";
import { forwardRef } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import s from "./home.module.css";

// Design.md §9.4 HomeHero. HeroPreview và nút "Xem báo cáo mẫu" là P1 (§0.1): chưa dựng thì ẩn hẳn.
const HomeHero = forwardRef<HTMLAnchorElement, { ttlMin: number }>(function HomeHero({ ttlMin }, ctaRef) {
  return <section className={s.hero} aria-labelledby="home-title">
    <div className={s.container}>
      <p className={s.eyebrow}>{vi.home.eyebrow}</p>
      <h1 id="home-title" className={s.heroTitle}>{vi.home.title}</h1>
      <p className={s.heroSub}>{vi.home.subtitle}</p>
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
  </section>;
});
export default HomeHero;
