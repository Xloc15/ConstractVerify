import { vi } from "../../i18n/vi";
import s from "../home/home.module.css";

// Chân trang dùng chung (Design.md §9.4 SiteFooter). Nền ink, chữ phụ brand-200, không dùng opacity.
export default function SiteFooter() {
  return <footer className={s.footer}>
    <div className={`${s.container} ${s.footerInner}`}>
      <div><strong>{vi.common.brand}</strong><p className={s.footerText}>{vi.common.disclaimer}</p></div>
    </div>
  </footer>;
}
