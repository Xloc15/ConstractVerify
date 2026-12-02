// Dịch sự kiện tiến độ (GET /sessions/{id}/progress) sang câu tiếng Việt. Code thuần, không LLM:
// mỗi mã sự kiện/mã lỗi có đúng một câu, để người dùng biết hệ thống đang làm gì và còn chạy.
import type { components } from "../api/types.gen";

export type Progress = components["schemas"]["SessionProgress"];
export type ProgressEvent = components["schemas"]["ProgressEvent"];
export type SubStepState = "pending" | "active" | "done";
export type SubStep = { key: string; label: string; state: SubStepState; detail?: string };
export type LogLine = { key: string; offsetS: number; text: string; tone: "info" | "warn" | "ok" };

const STEP_TEXT: Record<string, string> = {
  read_page: "đọc nội dung trang",
  extract: "đọc toàn bộ hợp đồng từ ảnh",
  extract_facts: "trích số liệu và điều khoản từ văn bản",
  extract_rental: "trích tiền thuê, tiền cọc, thời hạn từ văn bản",
};

const OUTCOME_TEXT: Record<string, string> = {
  LLM_TIMEOUT: "phản hồi quá lâu",
  VISION_TIMEOUT: "phản hồi quá lâu",
  LLM_API_ERROR: "đang quá tải hoặc gặp sự cố",
  VISION_API_ERROR: "đang quá tải hoặc gặp sự cố",
  LLM_RATE_LIMITED: "đã hết lượt dùng tạm thời",
  VISION_RATE_LIMIT: "đã hết lượt dùng tạm thời",
  LLM_CONNECTION_ERROR: "không kết nối được",
  INVALID_SCHEMA: "trả dữ liệu sai định dạng",
  LLM_OUTPUT_TRUNCATED: "trả kết quả bị cắt ngắn",
  LLM_NO_OUTPUT: "không trả kết quả",
};

const FAILED_TEXT: Record<string, string> = {
  LLM_ALL_PROVIDERS_FAILED: "mọi dịch vụ AI đều đang lỗi hoặc quá tải",
  EXTRACTION_SCHEMA_INVALID: "dữ liệu AI trả về chưa qua được kiểm tra bằng chứng",
  VISION_BUDGET_EXHAUSTED: "đã hết thời gian xử lý cho hồ sơ này",
  EXTRACTION_INTERNAL_ERROR: "lỗi xử lý nội bộ",
};

/** "dịch vụ AI chính" hoặc "dịch vụ dự phòng 1/2"; tên model hiển thị riêng, cho minh bạch. */
export function serviceName(index?: number | null) {
  return !index ? "dịch vụ AI chính" : `dịch vụ dự phòng ${index}`;
}

function sentence(e: ProgressEvent, pagesDone: number, pages?: number | null): LogLine["text"] | null {
  const svc = serviceName(e.fallback_index);
  switch (e.code) {
    case "start":
      return e.pages ? `Bắt đầu đọc hồ sơ ${e.pages} trang` : "Bắt đầu đọc hồ sơ";
    case "llm_start":
      if (e.step === "read_page") return null; // tránh lặp từng trang; đã có dòng "đọc xong trang"
      return `Gửi yêu cầu ${STEP_TEXT[e.step ?? ""] ?? "xử lý"} tới ${svc}${(e.attempt ?? 1) > 1 ? ` (thử lại lần ${e.attempt})` : ""}`;
    case "llm_wait":
      return `${capital(svc)} đang quá tải — chờ ${e.count} giây rồi thử lại (lượt bị từ chối không tính phí)`;
    case "llm_result":
      if (e.outcome === "accepted") {
        const secs = e.ms != null ? ` sau ${formatSeconds(e.ms)}` : "";
        return e.step === "read_page"
          ? `Đã đọc xong ${pagesDone}${pages ? `/${pages}` : ""} trang${secs}`
          : `${capital(svc)} đã trả kết quả${secs}`;
      }
      return `${capital(svc)} ${OUTCOME_TEXT[e.outcome ?? ""] ?? "gặp lỗi"} — hệ thống tự chuyển hướng xử lý`;
    case "validate":
      return "Đang đối chiếu từng số liệu với câu trích trong hợp đồng";
    case "repair":
      return `Một số số liệu chưa khớp bằng chứng — nhờ AI đọc lại (lượt ${e.attempt ?? 2})`;
    case "isolated":
      return `${e.count} trường chưa khớp được đánh dấu để bạn đối chiếu ở bước sau`;
    case "classify":
      return "Đang xác định loại hợp đồng và phạm vi luật áp dụng";
    case "done":
      return "Đã đọc xong hợp đồng";
    case "failed":
      return `Chưa đọc được: ${FAILED_TEXT[e.error_code ?? ""] ?? "đã xảy ra lỗi"}`;
    default:
      return null;
  }
}

function tone(e: ProgressEvent): LogLine["tone"] {
  if (e.code === "failed" || e.code === "llm_wait" || e.code === "repair" || e.code === "isolated") return "warn";
  if (e.code === "llm_result") return e.outcome === "accepted" ? "ok" : "warn";
  return e.code === "done" ? "ok" : "info";
}

const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
export const formatSeconds = (ms: number) => `${(ms / 1000).toLocaleString("vi-VN", { maximumFractionDigits: ms < 10000 ? 1 : 0 })} giây`;

const LOG_LINES = 12;

export type ProgressView = {
  current: string | null;
  currentModel: string | null;
  pages: number | null;
  pagesDone: number;
  steps: SubStep[];
  log: LogLine[];
  lastEventAt: number | null;
};

export function describeProgress(events: ProgressEvent[]): ProgressView {
  const start = events.find(e => e.code === "start");
  const pages = start?.pages ?? null;
  const t0 = events.length ? Date.parse(events[0].at) : 0;
  let pagesDone = 0;
  const log: LogLine[] = [];
  events.forEach((e, i) => {
    if (e.code === "llm_result" && e.step === "read_page" && e.outcome === "accepted") pagesDone += 1;
    const text = sentence(e, pagesDone, pages);
    if (text) log.push({ key: `${i}-${e.code}`, offsetS: Math.max(0, Math.round((Date.parse(e.at) - t0) / 1000)), text, tone: tone(e) });
  });

  const has = (code: string) => events.some(e => e.code === code);
  const readsPages = events.some(e => e.code === "llm_start" && e.step === "read_page");
  const whole = events.some(e => e.code === "llm_start" && e.step === "extract");
  const facts = events.some(e => e.code === "llm_start" && (e.step === "extract_facts" || e.step === "extract_rental"));
  const validated = has("validate");
  const classified = has("classify");
  const finished = has("done");
  const failed = has("failed");
  const state = (done: boolean, active: boolean): SubStepState => (done ? "done" : active && !failed ? "active" : "pending");

  const readDone = facts || validated || classified;
  const readDetail = readsPages ? `${pagesDone}${pages ? `/${pages}` : ""} trang`
    : facts ? "Dùng chữ có sẵn trong tệp PDF" : whole ? "Gửi ảnh các trang cho AI" : undefined;
  const isolated = [...events].reverse().find(e => e.code === "isolated");
  const repairing = has("repair") && !classified;
  const steps: SubStep[] = [
    { key: "read", label: "Đọc nội dung các trang", state: state(readDone, !!start), detail: readDetail },
    { key: "facts", label: "Trích số liệu và điều khoản", state: state(validated || classified, facts || whole) },
    { key: "verify", label: "Đối chiếu số liệu với câu trích", state: state(classified, validated),
      detail: repairing ? "AI đang đọc lại phần chưa khớp" : isolated ? `${isolated.count} trường cần bạn đối chiếu` : undefined },
    { key: "classify", label: "Xác định loại hợp đồng", state: state(finished, classified) },
  ];

  const last = events[events.length - 1];
  let current: string | null = null;
  if (last) {
    if (last.code === "llm_start" && last.step === "read_page") current = `Đang đọc nội dung trang (đã xong ${pagesDone}${pages ? `/${pages}` : ""})`;
    else if (last.code === "llm_start") current = `${capital(serviceName(last.fallback_index))} đang ${STEP_TEXT[last.step ?? ""] ?? "xử lý"}`;
    else if (last.code === "llm_result" && last.step === "read_page" && last.outcome === "accepted" && pages && pagesDone < pages) current = `Đang đọc nội dung trang (đã xong ${pagesDone}/${pages})`;
    else current = sentence(last, pagesDone, pages);
  }
  const lastCall = [...events].reverse().find(e => e.code === "llm_start");
  return {
    current,
    currentModel: lastCall && last?.code === "llm_start" ? lastCall.model ?? null : null,
    pages,
    pagesDone,
    steps,
    log: log.slice(-LOG_LINES).reverse(),
    lastEventAt: last ? Date.parse(last.at) : null,
  };
}
