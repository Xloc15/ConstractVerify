import { ArrowRight } from "lucide-react";
import BrandLogo from "./BrandLogo";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import FeatureGrid from "../home/FeatureGrid";
import PrivacyBand from "../home/PrivacyBand";
import s from "../home/home.module.css";
import AccountMenu from "./AccountMenu";

export default function SiteHeader({ showCta, ttlMin }: { showCta: boolean; ttlMin: number }) {
  const [scrolled, setScrolled] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll(); window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  useEffect(() => {
    if (!aboutOpen) return;
    const el = dialog.current;
    const previous = document.body.style.overflow;
    el?.showModal();
    document.body.style.overflow = "hidden";
    return () => { el?.close(); document.body.style.overflow = previous; };
  }, [aboutOpen]);
  return <>
    <header className={`${s.header} ${scrolled ? s.headerScrolled : ""}`}>
      <div className={`${s.container} ${s.headerInner}`}>
        <button type="button" className={`${s.logo} ${s.logoButton}`} aria-label="CVfy — mở About this" aria-haspopup="dialog" aria-expanded={aboutOpen} aria-controls="about-this" onClick={() => setAboutOpen(true)}><BrandLogo /></button>
        <button type="button" className={s.aboutTrigger} aria-haspopup="dialog" aria-expanded={aboutOpen} aria-controls="about-this" onClick={() => setAboutOpen(true)}>About this <span aria-hidden="true">▾</span></button>
        <AccountMenu />
        <Link to="/upload" className={`${s.btn} ${s.md} ${s.primary} ${s.headerCta} ${showCta ? "" : s.headerCtaHidden}`}
          aria-hidden={!showCta} tabIndex={showCta ? undefined : -1}>
          {vi.home.start}<ArrowRight size={16} strokeWidth={1.75} aria-hidden />
        </Link>
      </div>
    </header>
    <dialog id="about-this" ref={dialog} className={s.aboutDialog} aria-labelledby="about-title" onCancel={() => setAboutOpen(false)} onClose={() => setAboutOpen(false)} onClick={e => { if (e.target === e.currentTarget) { const r = e.currentTarget.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) setAboutOpen(false); } }}>
      <div className={s.aboutHeading}><h2 id="about-title">About this</h2><button type="button" autoFocus onClick={() => setAboutOpen(false)} aria-label="Đóng About this">Đóng ×</button></div>
      {aboutOpen && <><FeatureGrid /><PrivacyBand ttlMin={ttlMin} /></>}
    </dialog>
  </>;
}
