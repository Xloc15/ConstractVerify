import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { vi } from "../../i18n/vi";
import s from "./home.module.css";

// Design.md §9.4 FinalCta: lặp lại đúng hành động chính của trang (§1.5).
export default function FinalCta() {
  return <section className={s.section}>
    <div className={s.container}>
      <div className={s.final}>
        <h2 className={s.finalTitle}>{vi.home.finalTitle}</h2>
        <p className={s.finalBody}>{vi.home.finalBody}</p>
        <Link to="/upload" className={`${s.btn} ${s.lg} ${s.primary}`}>
          {vi.home.start}<ArrowRight size={16} strokeWidth={1.75} aria-hidden />
        </Link>
      </div>
    </div>
  </section>;
}
