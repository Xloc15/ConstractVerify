import { useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import { vi } from "../../i18n/vi";
import s from "./home.module.css";

// Mỗi ảnh khớp đúng nội dung bước: Tải lên · Kiểm tra số liệu · Nhận kết quả.
const IMAGES = ["/images/how-upload.svg", "/images/how-verify.svg", "/images/how-result.svg"];
// matchMedia không có ở trình duyệt rất cũ và môi trường test (jsdom): coi như không giảm chuyển động.
const reduceMotionQuery = () =>
  typeof window.matchMedia === "function" ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;

// Illustration only: the steps do not indicate an actual analysis in progress.
export default function HowItWorks({ maxPages }: { maxPages: number }) {
  const steps = vi.home.how(maxPages);
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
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
  useEffect(() => {
    if (paused || hovered || focused || !visible || !tabVisible || reducedMotion) return;
    const timer = window.setInterval(() => setActive(value => (value + 1) % IMAGES.length), 4500);
    return () => window.clearInterval(timer);
  }, [paused, hovered, focused, visible, tabVisible, reducedMotion]);
  return <section ref={section} id="how" className={s.section} aria-labelledby="how-title">
    <div className={s.container}>
      <div className={s.howHeading}>
        <h2 id="how-title" className={s.h2}>{vi.home.howTitle}</h2>
        {!reducedMotion && <button type="button" className={s.motionToggle} onClick={() => setPaused(value => !value)}>
          {paused ? <Play size={16} aria-hidden /> : <Pause size={16} aria-hidden />}{paused ? "Tiếp tục chuyển ảnh" : "Tạm dừng chuyển ảnh"}
        </button>}
      </div>
      <div className={s.howShowcase} onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)} onFocusCapture={() => setFocused(true)} onBlurCapture={e => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setFocused(false); }}>
        <div className={s.howIllustration} aria-hidden="true">
          {IMAGES.map((src, index) => <div key={src} className={`${s.howSlide} ${active === index ? s.howSlideActive : ""}`}>
            <img src={src} alt="" width={320} height={240} decoding="async" />
            <span className={s.howImageCaption}>{index + 1} / 3 · {steps[index].title}</span>
          </div>)}
        </div>
        <ol className={s.howSteps}>{steps.map((step, index) => <li key={step.title}>
          <button type="button" aria-pressed={active === index} className={`${s.howStepButton} ${active === index ? s.howStepActive : ""}`} onClick={() => { setActive(index); setPaused(true); }}>
            <span className={s.stepNo} aria-hidden>{index + 1}</span>
            <span><strong className={s.howStepTitle}>{step.title}</strong><span className={s.howStepBody}>{step.body}</span></span>
          </button>
        </li>)}</ol>
      </div>
    </div>
  </section>;
}
