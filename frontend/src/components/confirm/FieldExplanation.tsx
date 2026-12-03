import type { components } from "../../api/types.gen";
import { summarize } from "../common/DraftEditor";
import { ui } from "../../i18n/intake";
import { BRAND_LOGO_SRC } from "../common/BrandLogo";

type Explanation = components["schemas"]["FieldExplanation-Output"];
const reasons: Record<string, string> = {
  SOURCE_CONTEXT_ONLY: "Đoạn trích là ngữ cảnh của trường; khớp vị trí không chứng minh mọi thành phần đã được đọc đúng.",
  SOURCE_UNAVAILABLE: "Chưa có đoạn nguồn để đối chiếu.",
  SOURCE_LOCATION_UNVERIFIED: "Có nguồn chưa khớp trang hoặc đoạn văn bản. Cần đối chiếu bản gốc.",
  USER_VALUE_NOT_SOURCE_QUOTE: "Giá trị hiện tại do bạn chỉnh sửa; không coi câu gốc là bằng chứng cho giá trị mới.",
  CODE_DERIVED_REQUIRES_CONFIRMATION: "Giá trị được code suy ra từ dữ liệu liên quan và cần được xác nhận.",
  VALUE_UNAVAILABLE: "Chưa có giá trị. Không được hiểu là bằng 0.",
  SOURCE_NEEDS_REVIEW: "Nguồn còn thiếu hoặc mơ hồ; cần đối chiếu.",
  SOURCE_READING_NEEDS_REVIEW: "Trang có cảnh báo đọc văn bản; kiểm tra ảnh gốc.",
  FIELD_RECOVERED_NEEDS_REVIEW: "Trường đã qua xử lý dữ liệu không hợp lệ; cần kiểm tra lại nguồn.",
};
export function displayValue(json: string): string {
  try {
    const value = JSON.parse(json);
    if (value == null) return "Chưa có dữ liệu";
    if (typeof value === "number") return value.toLocaleString("vi-VN");
    if (typeof value === "string") return value;
    return summarize(value);
  } catch { return "Không đọc được dữ liệu giải thích"; }
}
export default function FieldExplanation({ explanation: e }: { explanation: Explanation }) {
  return <details className="field-explanation">
    <summary><img className="explanation-logo" src={BRAND_LOGO_SRC} alt="" width={90} height={30} />Vì sao có giá trị này? · {ui.fieldLabels[e.path] ?? "Điều kiện hợp đồng"}</summary>
    <div className="explanation-content"><dl className="explanation-values"><div className="explanation-note"><dt>Giá trị trích xuất ban đầu</dt><dd>{displayValue(e.original_value_json)}</dd></div>
      <div className="explanation-note"><dt>Giá trị hiện tại</dt><dd>{displayValue(e.current_value_json)}</dd></div>
      <div className="explanation-note"><dt>Nguồn giá trị hiện tại</dt><dd>{{ extracted: "Trích xuất từ tài liệu", user_edited: "Người dùng chỉnh sửa", derived: "Code suy ra" }[e.source]}</dd></div></dl>
    <ul>{e.reason_codes.map(code => <li className="explanation-note" key={code}>{reasons[code] ?? "Có giới hạn cần kiểm tra thêm."}</li>)}</ul>
    {e.component_paths.length > 1 && <p className="explanation-note">Trường có nhiều thành phần; nguồn bên dưới là ngữ cảnh chung, chưa phải bằng chứng riêng cho từng thành phần.</p>}
    {e.sources.map((source, i) => <div className="explanation-note" key={i}>
      <p>{source.location_checked ? "Đã khớp vị trí trong văn bản" : "Chưa khớp vị trí nguồn"} · Trang {source.evidence.page}</p>
      {source.reading_method === "vision" && <p>Vision đọc ảnh · {source.reader_model ?? "Chưa ghi nhận model"}. Câu trích chưa được xác minh độc lập với ảnh gốc.</p>}
      <blockquote>{source.evidence.quote ?? "Chưa có câu trích."}</blockquote>
    </div>)}
    {!!e.dependency_paths.length && <p className="explanation-note">Dữ liệu liên quan: {e.dependency_paths.map(p => ui.fieldLabels[p] ?? (p.startsWith("money_items") ? "Các khoản tiền" : "Quy tắc và lịch trả")).join(", ")}.</p>}
    <p className="explanation-note muted">Thông tin này hỗ trợ đối chiếu nguồn, không phải điểm chính xác hoặc kết luận pháp lý.</p>
    </div>
  </details>;
}
