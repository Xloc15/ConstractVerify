import { useEffect, useRef, useState, type ReactNode } from "react";
import s from "./home.module.css";

/** Hiện dần nội dung khi người dùng cuộn tới. Không có IntersectionObserver (trình duyệt cũ,
 *  jsdom) thì hiện ngay; người dùng bật giảm chuyển động thì CSS tắt hiệu ứng. */
export default function Reveal({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(() => typeof IntersectionObserver === "undefined");
  useEffect(() => {
    const el = ref.current;
    if (!el || shown) return;
    const io = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) { setShown(true); io.disconnect(); }
    }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [shown]);
  return <div ref={ref} className={`${s.reveal} ${shown ? s.revealShown : ""} ${className}`} style={{ transitionDelay: `${delay}ms` }}>
    {children}
  </div>;
}
