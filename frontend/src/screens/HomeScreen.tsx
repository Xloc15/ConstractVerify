import { useEffect, useRef, useState } from "react";
import { DEFAULT_LIMITS, loadLimits, type Limits } from "../api/config";
import SiteFooter from "../components/common/SiteFooter";
import SiteHeader from "../components/common/SiteHeader";
import HomeHero from "../components/home/HomeHero";
import HowItWorks from "../components/home/HowItWorks";
import s from "../components/home/home.module.css";
import { vi } from "../i18n/vi";

// Trang chủ bản gọn, mức P0 (Design.md §0.1, §9.4). Các khối P1/P2 (HeroPreview, TrustPoints,
// ScopeList, Faq) chưa dựng nên ẩn hẳn. Screen chỉ lấy cấu hình rồi truyền xuống View.
export default function HomeScreen() {
  const [limits, setLimits] = useState<Limits>({ ...DEFAULT_LIMITS });
  useEffect(() => { loadLimits().then(setLimits); }, []);
  return <HomeView maxPages={limits.max_pages} ttlMin={limits.session_ttl_min} />;
}

export function HomeView({ maxPages, ttlMin }: { maxPages: number; ttlMin: number }) {
  const heroCta = useRef<HTMLAnchorElement>(null);
  const [heroCtaVisible, setHeroCtaVisible] = useState(true);
  useEffect(() => {
    const el = heroCta.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([entry]) => setHeroCtaVisible(entry.isIntersecting));
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return <div className={s.page}>
    <a href="#main" className="skip-link">{vi.common.skip}</a>
    <SiteHeader showCta={!heroCtaVisible} ttlMin={ttlMin} />
    <main id="main" className={s.main}>
      <HomeHero ref={heroCta} ttlMin={ttlMin} />
      <HowItWorks maxPages={maxPages} />
    </main>
    <SiteFooter />
  </div>;
}
