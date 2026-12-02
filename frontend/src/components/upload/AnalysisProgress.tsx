import { useEffect, useState } from "react";
import { AlertTriangle, Check, Circle, LoaderCircle } from "lucide-react";
import { describeProgress, formatSeconds } from "../../i18n/progress";
import type { ProgressState } from "../../upload/useProgress";

const stages = ["Chuẩn bị tài liệu", "Tải tài liệu lên", "Đọc và trích xuất dữ liệu"];
const STALE_CONTACT_S = 10;

// Giảm độ trễ cảm nhận: chỉ hiện điều hệ thống THẬT đang làm (sự kiện từ máy chủ), không có
// phần trăm giả. Khi chưa có sự kiện (chế độ chạy thử), vẫn hiện 3 bước lớn và thời gian chờ.
export default function AnalysisProgress({ stage, progress }: { stage: number; progress?: ProgressState }) {
  const [started] = useState(() => Date.now());
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.floor((now - started) / 1000));
  const view = describeProgress(progress?.data?.events ?? []);
  const live = stage === 2 && view.steps.some(s => s.state !== "pending");
  const contactAgo = progress?.lastContact ? Math.max(0, Math.floor((now - progress.lastContact) / 1000)) : null;
  const stepElapsed = view.lastEventAt != null ? Math.max(0, now - (progress?.clockOffsetMs ?? 0) - view.lastEventAt) : null;

  return <section className="analysis-progress" aria-label="Tiến trình xử lý">
    <div className="section-heading"><h2>Đang xử lý hồ sơ</h2><LoaderCircle className="spin" size={20} aria-hidden="true" /></div>
    <p className="muted">Đã chờ {seconds} giây · Thời gian chờ thực tế</p>
    <ol>{stages.map((name, index) => <li key={name} aria-current={stage === index ? "step" : undefined}>
      <span className="phase-icon" aria-hidden="true">{index < stage ? <Check size={16} /> : index + 1}</span>
      <span>{name}<small>{index < stage ? "Đã hoàn tất" : index === stage ? "Đang thực hiện" : "Chưa bắt đầu"}</small></span>
    </li>)}</ol>

    {live && <div className="progress-live">
      <ul className="progress-substeps" aria-label="Các bước đọc hợp đồng">{view.steps.map(step => <li key={step.key} data-state={step.state}>
        <span className="substep-icon" aria-hidden="true">{step.state === "done" ? <Check size={14} /> : step.state === "active" ? <LoaderCircle className="spin" size={14} /> : <Circle size={10} />}</span>
        <span>{step.label}{step.detail && <small>{step.detail}</small>}</span>
        <span className="visually-hidden">{step.state === "done" ? "Đã xong" : step.state === "active" ? "Đang làm" : "Chưa tới"}</span>
      </li>)}</ul>
      {view.current && <p className="progress-current" role="status" aria-live="polite">
        <strong>{view.current}</strong>
        {stepElapsed != null && stepElapsed >= 3000 && <span className="muted"> · {formatSeconds(Math.floor(stepElapsed / 1000) * 1000)}</span>}
        {view.currentModel && <small className="muted">Mô hình: {view.currentModel}</small>}
      </p>}
    </div>}

    {stage === 2 && contactAgo != null && (contactAgo <= STALE_CONTACT_S
      ? <p className="progress-heartbeat"><span className="pulse" aria-hidden="true" />Máy chủ đang hoạt động · cập nhật {contactAgo === 0 ? "vừa xong" : `${contactAgo} giây trước`}</p>
      : <p className="progress-heartbeat stale"><AlertTriangle size={14} aria-hidden="true" />Chưa nhận được cập nhật {contactAgo} giây — có thể do mạng chậm. Đừng tải lại trang.</p>)}

    {!live && <p role="status">{stage === 2 ? "Tài liệu đã được gửi. Đang chờ dịch vụ đọc và kiểm tra dữ liệu; chưa có kết quả xác nhận." : "Giữ trang này mở trong khi chuẩn bị và gửi tài liệu."}</p>}
    {seconds >= 45 && <p className="notice">Yêu cầu đang mất nhiều thời gian{live ? ", nhưng hệ thống vẫn đang xử lý (xem nhật ký bên dưới)" : ""}. Bạn có thể tiếp tục chờ — tải lại trang sẽ phải đọc lại từ đầu. Chọn Dừng chờ nếu muốn thử lại sau.</p>}

    {live && view.log.length > 0 && <details className="progress-log" open>
      <summary>Nhật ký xử lý</summary>
      <ol reversed>{view.log.map(line => <li key={line.key} data-tone={line.tone}><span className="muted">+{line.offsetS}s</span> {line.text}</li>)}</ol>
    </details>}
    <p className="muted">Tiếp theo: bạn đối chiếu số liệu với bản gốc, sau đó hệ thống tính toán và rà soát điều khoản.</p>
  </section>;
}
