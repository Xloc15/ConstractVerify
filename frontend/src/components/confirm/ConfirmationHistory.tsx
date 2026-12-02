import type { components } from "../../api/types.gen";
import { displayValue } from "./FieldExplanation";
import { ui } from "../../i18n/intake";

export default function ConfirmationHistory({ explanation: e }: { explanation: components["schemas"]["IntakeExplanation-Output"] }) {
  return <details className="panel"><summary>Lịch sử xác nhận · phiên bản {e.confirmed_version}</summary>
    {!e.history_complete && <p>Không có lịch sử đầy đủ của các lần xác nhận trước khi bổ sung tính năng này.</p>}
    {e.history_truncated && <p>Lịch sử đã được rút gọn theo giới hạn 200 thay đổi và dung lượng lưu trữ trong phiên.</p>}
    {!e.changes.length && <p>Chưa ghi nhận thay đổi giá trị so với dữ liệu trích xuất.</p>}
    {e.changes.map((change, i) => <article key={i}><strong>Phiên bản {change.version} · {ui.fieldLabels[change.path] ?? (change.path === "lender_kind" ? "Loại bên cho vay" : "Khoản tiền / quyết định xác nhận")}</strong>
      <p>Trước: {displayValue(change.before_json)}</p><p>Sau: {displayValue(change.after_json)}</p></article>)}
    <p>Lịch sử được lưu cùng phiên và xóa khi phiên hết hạn hoặc bị xóa.</p>
  </details>;
}
