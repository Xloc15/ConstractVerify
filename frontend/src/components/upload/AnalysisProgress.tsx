import { useEffect, useState } from "react";
import { Check, LoaderCircle } from "lucide-react";

const stages = ["Chuẩn bị tài liệu", "Tải tài liệu lên", "Đọc và trích xuất dữ liệu"];
export default function AnalysisProgress({ stage }: { stage: number }) {
  const [started] = useState(() => Date.now());
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [started]);
  return <section className="analysis-progress" aria-label="Tiến trình xử lý">
    <div className="section-heading"><h2>Đang xử lý hồ sơ</h2><LoaderCircle className="spin" size={20} aria-hidden="true" /></div>
    <p className="muted">Đã chờ {seconds} giây · Thời gian chờ thực tế</p>
    <ol aria-live="polite">{stages.map((name, index) => <li key={name} aria-current={stage === index ? "step" : undefined}>
      <span className="phase-icon" aria-hidden="true">{index < stage ? <Check size={16} /> : index + 1}</span>
      <span>{name}<small>{index < stage ? "Đã hoàn tất" : index === stage ? "Đang thực hiện" : "Chưa bắt đầu"}</small></span>
    </li>)}</ol>
    <p role="status">{stage === 2 ? "Tài liệu đã được gửi. Đang chờ dịch vụ đọc và kiểm tra dữ liệu; chưa có kết quả xác nhận." : "Giữ trang này mở trong khi chuẩn bị và gửi tài liệu."}</p>
    {seconds >= 45 && <p className="notice">Yêu cầu đang mất nhiều thời gian. Bạn có thể tiếp tục chờ hoặc chọn Dừng chờ; máy chủ có thể vẫn đang xử lý.</p>}
    <p className="muted">Tiếp theo: bạn đối chiếu số liệu với bản gốc, sau đó hệ thống tính lãi và rà soát điều khoản.</p>
  </section>;
}
