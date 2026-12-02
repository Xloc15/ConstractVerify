import { useEffect, useRef, useState, type CSSProperties } from "react";
import { vi } from "../../i18n/vi";
import s from "./home.module.css";

// Mỗi ảnh khớp đúng nội dung bước: Tải lên · Kiểm tra số liệu · Nhận kết quả.
export const HOW_IMAGES = ["/images/how-upload.svg", "/images/how-verify.svg", "/images/how-result.svg"];
const INTERVAL_MS = 4500;
// matchMedia không có ở trình duyệt rất cũ và môi trường test (jsdom): coi như không giảm chuyển động.
const reduceMotionQuery = () =>
  typeof window.matchMedia === "function" ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;

// Các bước tự chuyển liên tục sang bước tiếp theo. Bấm một bước thì hiện bước đó rồi tiếp tục chạy.
// Chỉ dừng khi khối không nằm trên màn hình, tab bị ẩn hoặc người dùng bật giảm chuyển động.
export default function HowItWorks({ maxPages }: { maxPages: number }) {
  const steps = vi.home.how(maxPages);
  const [active, setActive] = useState(0);
  const [cycle, setCycle] = useState(0);
  const [visible, setVisible] = useState(false);
  const [tabVisible, setTabVisible] = useState(!document.hidden);
  const [reducedMotion, setReducedMotion] = useState(() => reduceMotionQuery()?.matches ?? false);
  const section = useRef<HTMLElement>(null);
  useEffect(() => {
    const media = reduceMotionQuery();
    const onMotion = () => setReducedMotion(media?.matches ?? false);
    const onVisibility = () => setTabVisible(!document.hidden);
    media?.addEventListener("change", onMotion);
    document.addEventListener("visibilitychange", onVisibility);
    const observer = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.15 });
    if (section.current) observer?.observe(section.current);
    if (!observer) setVisible(true);
    return () => { media?.removeEventListener("change", onMotion); document.removeEventListener("visibilitychange", onVisibility); observer?.disconnect(); };
  }, []);
  const running = visible && tabVisible && !reducedMotion;
  useEffect(() => {
    if (!running) return;
    const timer = window.setTimeout(() => setActive(value => (value + 1) % HOW_IMAGES.length), INTERVAL_MS);
    return () => window.clearTimeout(timer);
  }, [running, active, cycle]);
  return <section ref={section} id="how" className={s.section} aria-labelledby="how-title">
    <div className={s.container}>
      <h2 id="how-title" className={s.h2}>{vi.home.howTitle}</h2>
      <div className={s.howShowcase}>
        <div className={s.howIllustration} aria-hidden="true">
          {HOW_IMAGES.map((src, index) => <div key={src} className={`${s.howSlide} ${active === index ? s.howSlideActive : ""}`}>
            <img src={src} alt="" width={320} height={240} decoding="async" />
            <span className={s.howImageCaption}>{index + 1} / 3 · {steps[index].title}</span>
          </div>)}
        </div>
        <ol className={s.howSteps}>{steps.map((step, index) => <li key={step.title}>
          <button type="button" aria-pressed={active === index} className={`${s.howStepButton} ${active === index ? s.howStepActive : ""}`}
            onClick={() => { setActive(index); setCycle(c => c + 1); }}>
            <span className={s.stepNo} aria-hidden>{index + 1}</span>
            <span><strong className={s.howStepTitle}>{step.title}</strong><span className={s.howStepBody}>{step.body}</span></span>
            {active === index && running && <span key={`${active}-${cycle}`} className={s.howStepProgress} style={{ "--how-interval": `${INTERVAL_MS}ms` } as CSSProperties} aria-hidden />}
          </button>
        </li>)}</ol>
      </div>
    </div>
  </section>;
}
