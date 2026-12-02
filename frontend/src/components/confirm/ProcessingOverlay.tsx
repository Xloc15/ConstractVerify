import { useEffect, useRef, useState } from "react";
import { Check, LoaderCircle } from "lucide-react";

const STEPS = ["Lưu số liệu bạn đã xác nhận", "Tính toán các con số chính", "Đối chiếu điều khoản với quy định pháp luật"];
const STEP_MS = 650;
const REDIRECT_MS = 1400;

/** Lớp phủ sau khi bấm "Xác nhận dữ liệu": cho thấy hệ thống đang xử lý, báo thành công rồi tự
 *  chuyển sang màn Kết quả. Các bước chỉ là tiến trình minh họa của luồng thật phía sau
 *  (lưu → tính → rà soát); màn Kết quả vẫn chờ báo cáo thật từ máy chủ. */
export default function ProcessingOverlay({ done, onDone }: { done: boolean; onDone: () => void }) {
  const [step, setStep] = useState(0);
  const callback = useRef(onDone); callback.current = onDone;
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { box.current?.focus(); }, []);
  useEffect(() => {
    // Khi chưa lưu xong, dừng ở bước cuối cùng chưa xong thay vì giả vờ đã hoàn tất.
    const limit = done ? STEPS.length : STEPS.length - 1;
    if (step >= limit) return;
    const t = window.setTimeout(() => setStep(n => n + 1), STEP_MS);
    return () => window.clearTimeout(t);
  }, [step, done]);
  const finished = done && step >= STEPS.length;
  useEffect(() => {
    if (!finished) return;
    const t = window.setTimeout(() => callback.current(), REDIRECT_MS);
    return () => window.clearTimeout(t);
  }, [finished]);
  return <div className="processing-overlay" role="dialog" aria-modal="true" aria-labelledby="processing-title">
    <div className="processing-box" ref={box} tabIndex={-1}>
      <div className={`processing-orb ${finished ? "done" : ""}`} aria-hidden="true">
        {finished ? <Check size={34} strokeWidth={2.5} /> : <LoaderCircle size={34} className="spin" />}
      </div>
      <h2 id="processing-title">{finished ? "Đã xác nhận dữ liệu" : "Đang xử lý hợp đồng…"}</h2>
      <ol className="processing-steps">{STEPS.map((label, i) => <li key={label} data-state={i < step ? "done" : i === step ? "active" : "pending"}>
        <span aria-hidden="true">{i < step ? <Check size={14} /> : i === step ? <LoaderCircle size={14} className="spin" /> : i + 1}</span>{label}
      </li>)}</ol>
      <p role="status" aria-live="polite">{finished ? "Đang chuyển sang trang Kết quả…" : "Vui lòng giữ trang này mở."}</p>
      {finished && <button type="button" className="primary" onClick={() => callback.current()}>Xem kết quả ngay</button>}
    </div>
  </div>;
}
