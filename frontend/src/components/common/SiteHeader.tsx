import { ArrowRight, Scale } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import s from "../home/home.module.css";
import AccountMenu from "./AccountMenu";

// Header công khai (Design.md §5.1). Nút chính chỉ hiện khi nút ở hero đã cuộn khỏi màn (§1.5),
// để trong một khung nhìn chỉ thấy một nút primary.
export default function SiteHeader({ showCta, links }: { showCta: boolean; links: { href: string; label: string }[] }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll(); window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return <header className={`${s.header} ${scrolled ? s.headerScrolled : ""}`}>
    <div className={`${s.container} ${s.headerInner}`}>
      <Link to="/" className={s.logo}><span className={s.logoMark} aria-hidden><Scale size={18} strokeWidth={1.75} /></span>{vi.common.brand}</Link>
      <nav className={s.nav} aria-label="Trang chủ">{links.map(l => <a key={l.href} href={l.href}>{l.label}</a>)}</nav>
      <AccountMenu />
      <Link to="/upload" className={`${s.btn} ${s.md} ${s.primary} ${s.headerCta} ${showCta ? "" : s.headerCtaHidden}`}
        aria-hidden={!showCta} tabIndex={showCta ? undefined : -1}>
        {vi.home.start}<ArrowRight size={16} strokeWidth={1.75} aria-hidden />
      </Link>
    </div>
  </header>;
}
