import { ListChecks, Percent, ShieldAlert } from "lucide-react";
import { vi } from "../../i18n/vi";
import s from "./home.module.css";

// Design.md §9.4 FeatureGrid. Icon dùng màu thương hiệu, không dùng màu ngữ nghĩa (§6).
const ICONS = [Percent, ListChecks, ShieldAlert];

export default function FeatureGrid() {
  return <section id="what" className={s.section} aria-labelledby="what-title">
    <div className={s.container}>
      <h2 id="what-title" className={s.h2}>{vi.home.featuresTitle}</h2>
      <p className={s.sectionSub}>{vi.home.featuresSubtitle}</p>
      <div className={s.grid3}>{vi.home.features.map((f, i) => {
        const Icon = ICONS[i];
        return <article key={f.title} className={s.card}>
          <span className={s.iconTile} aria-hidden><Icon size={20} strokeWidth={1.75} /></span>
          <h3 className={s.cardTitle}>{f.title}</h3>
          <p className={s.cardBody}>{f.body}</p>
          <p className={s.example}>Ví dụ: {f.example}</p>
        </article>;
      })}</div>
    </div>
  </section>;
}
