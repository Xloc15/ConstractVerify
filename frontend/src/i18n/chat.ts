// Câu chữ của trợ lý hỏi đáp theo hợp đồng. Gợi ý câu hỏi sinh bằng code từ báo cáo (không LLM).
import type { components } from "../api/types.gen";

type Report = components["schemas"]["Report"];

export const chatText = {
  heading: "Hỏi về hợp đồng này",
  intro: "Trợ lý chỉ trả lời dựa trên hợp đồng bạn vừa kiểm tra và báo cáo ở trên. Mỗi câu trả lời kèm nguồn để bạn tự đối chiếu.",
  empty: "Chưa có câu hỏi nào. Chọn một gợi ý bên dưới hoặc tự đặt câu hỏi.",
  placeholder: "Ví dụ: Khoản phí nào làm tăng chi phí vay của tôi?",
  placeholderRental: "Ví dụ: Nếu tôi trả nhà sớm thì có mất tiền cọc không?",
  send: "Gửi",
  thinking: "Đang soạn câu trả lời và kiểm tra nguồn, con số trước khi hiển thị…",
  sources: "Nguồn",
  openSource: "Mở văn bản gốc",
  suggest: "Câu hỏi gợi ý",
  left: (n: number) => `Còn ${n} câu hỏi`,
  exhausted: "Bạn đã dùng hết số câu hỏi cho hợp đồng này. Các câu trả lời trước vẫn được giữ trong phiên.",
  disclaimer: "Thông tin chỉ để tham khảo, không thay thế tư vấn pháp lý. Hội thoại bị xóa cùng phiên.",
  disclaimerSaved: "Thông tin chỉ để tham khảo, không thay thế tư vấn pháp lý. Hội thoại được lưu (mã hóa) cùng bản ghi và bị xóa khi bạn xóa bản ghi.",
  outcome: {
    out_of_scope: "Ngoài phạm vi hợp đồng này",
    guarded: "Không kiểm chứng được từ dữ liệu — đã thay bằng câu trả lời an toàn",
  } as Record<string, string>,
};

const VERDICT: Record<Report["verdict"], string> = {
  safe: "an toàn", caution: "cần cân nhắc", high_risk: "rủi ro cao", insufficient: "chưa đủ căn cứ",
};

/** Tối đa 4 câu, ưu tiên điều người dùng thường muốn hỏi ngay sau khi đọc kết luận. */
export function suggestedQuestions(report: Report): string[] {
  const out = [`Vì sao hợp đồng được đánh giá là "${VERDICT[report.verdict]}"?`];
  if (report.contract_type === "rental_housing") {
    for (const f of report.findings.slice(0, 2)) out.push(`Giải thích giúp tôi điểm "${f.title}".`);
    out.push("Nếu tôi trả nhà trước hạn thì tiền cọc được xử lý thế nào?");
    out.push("Tôi nên đề nghị sửa điều khoản nào trước khi ký?");
    return out.slice(0, 4);
  }
  for (const f of report.findings.slice(0, 2)) out.push(`Giải thích giúp tôi điểm "${f.title}".`);
  if (report.numbers) out.push("Chi phí vay thực tế của tôi được tính như thế nào?");
  out.push("Tôi nên hỏi lại bên cho vay điều gì trước khi ký?");
  if (report.glossary[0]) out.push(`"${report.glossary[0].term}" nghĩa là gì?`);
  return out.slice(0, 4);
}
