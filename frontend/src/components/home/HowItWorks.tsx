import { vi } from "../../i18n/vi";
import s from "./home.module.css";

// Design.md §9.4 HowItWorks. Số trang tối đa lấy từ cấu hình, không viết cứng.
export default function HowItWorks({ maxPages }: { maxPages: number }) {
  return <section id="how" className={s.section} aria-labelledby="how-title">
    <div className={s.container}>
      <h2 id="how-title" className={s.h2}>{vi.home.howTitle}</h2>
      <ol className={s.steps}>{vi.home.how(maxPages).map((step, i) =>
        <li key={step.title} className={s.step}>
          <span className={s.stepNo} aria-hidden>{i + 1}</span>
          <h3 className={s.stepTitle}>{step.title}</h3>
          <p className={s.stepBody}>{step.body}</p>
        </li>)}
      </ol>
    </div>
  </section>;
}
