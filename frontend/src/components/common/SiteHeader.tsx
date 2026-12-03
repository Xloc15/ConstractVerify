import { ArrowRight } from "lucide-react";
import BrandLogo from "./BrandLogo";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import s from "../home/home.module.css";
import AccountMenu from "./AccountMenu";

const SECTIONS = [["what", vi.home.nav.what], ["how", vi.home.nav.how], ["privacy", vi.home.nav.privacy]] as const;

// Header trang chủ: logo, liên kết cuộn tới từng khối, cụm tài khoản và nút bắt đầu.
export default function SiteHeader({ showCta }: { showCta: boolean }) {
  const [scrolled, setScrolled] = useState(false);
  const [active, setActive] = useState("");
  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 8);
      // Khối đang đọc: khối cuối cùng có đỉnh đã vượt qua nửa trên màn hình.
      let current = "";
      for (const [id] of SECTIONS) {
        const el = document.getElementById(id);
        if (el && el.getBoundingClientRect().top < window.innerHeight * 0.4) current = id;
      }
      setActive(current);
    };
    onScroll(); window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return <header className={`${s.header} ${scrolled ? s.headerScrolled : ""}`}>
    <div className={`${s.container} ${s.headerInner}`}>
      <a href="#main" className={s.logo} aria-label="CVfy — về đầu trang" onClick={e => { e.preventDefault(); window.scrollTo({ top: 0, behavior: "smooth" }); }}><BrandLogo /></a>
      <nav className={s.nav} aria-label="Các phần của trang">
        {SECTIONS.map(([id, label]) => <a key={id} href={`#${id}`} aria-current={active === id ? "true" : undefined}>{label}</a>)}
      </nav>
      <Link to="/upload" className={`${s.btn} ${s.md} ${s.primary} ${s.headerCta} ${showCta ? "" : s.headerCtaHidden}`}
        aria-hidden={!showCta} tabIndex={showCta ? undefined : -1}>
        {vi.home.start}<ArrowRight size={16} strokeWidth={1.75} aria-hidden />
      </Link>
      {/* Cụm tài khoản luôn sát lề phải của header. */}
      <div className={s.headerAccount}><AccountMenu /></div>
    </div>
  </header>;
}
