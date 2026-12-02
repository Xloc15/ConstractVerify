import { useEffect, useRef, useState } from "react";
import { DEFAULT_LIMITS, loadLimits, type Limits } from "../api/config";
import SiteFooter from "../components/common/SiteFooter";
import SiteHeader from "../components/common/SiteHeader";
import FeatureGrid from "../components/home/FeatureGrid";
import FinalCta from "../components/home/FinalCta";
import HomeHero from "../components/home/HomeHero";
import HowItWorks from "../components/home/HowItWorks";
import PrivacyBand from "../components/home/PrivacyBand";
import Reveal from "../components/home/Reveal";
import s from "../components/home/home.module.css";
import { vi } from "../i18n/vi";

// Trang chủ một trang: người dùng cuộn xuống để khám phá dần — Kiểm tra gì → Cách hoạt động →
// Dữ liệu của bạn → Lời mời bắt đầu. Mỗi khối hiện dần khi cuộn tới (Reveal).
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
    <SiteHeader showCta={!heroCtaVisible} />
    <main id="main" className={s.main}>
      <HomeHero ref={heroCta} ttlMin={ttlMin} />
      <Reveal><FeatureGrid /></Reveal>
      <Reveal><HowItWorks maxPages={maxPages} /></Reveal>
      <Reveal><PrivacyBand ttlMin={ttlMin} /></Reveal>
      <Reveal><FinalCta /></Reveal>
    </main>
    <SiteFooter />
  </div>;
}
