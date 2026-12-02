import type { components } from "../api/types.gen";

type Verdict = components["schemas"]["Verdict"];

/** Nhãn kết luận trên danh sách lịch sử (khớp ReportBody). */
export const VERDICT_LABEL: Record<Verdict, string> = {
  safe: "An toàn theo dữ liệu đã kiểm tra",
  caution: "Cần cân nhắc",
  high_risk: "Rủi ro cao",
  insufficient: "Chưa đủ căn cứ",
};
