import { useEffect, useRef, useState } from "react";
import { DEFAULT_LIMITS, loadLimits, type Limits } from "../api/config";
import SiteFooter from "../components/common/SiteFooter";
import SiteHeader from "../components/common/SiteHeader";
import FeatureGrid from "../components/home/FeatureGrid";
import FinalCta from "../components/home/FinalCta";
import HomeHero from "../components/home/HomeHero";
import HowItWorks from "../components/home/HowItWorks";
import PrivacyBand from "../components/home/PrivacyBand";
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
  const links = [
    { href: "#what", label: vi.home.nav.what },
    { href: "#how", label: vi.home.nav.how },
    { href: "#privacy", label: vi.home.nav.privacy },
  ];
  return <div className={s.page}>
    <a href="#main" className="skip-link">{vi.common.skip}</a>
    <SiteHeader showCta={!heroCtaVisible} links={links} />
    <main id="main" className={s.main}>
      <HomeHero ref={heroCta} ttlMin={ttlMin} />
      <FeatureGrid />
      <HowItWorks maxPages={maxPages} />
      <PrivacyBand ttlMin={ttlMin} />
      <FinalCta />
    </main>
    <SiteFooter />
  </div>;
}
