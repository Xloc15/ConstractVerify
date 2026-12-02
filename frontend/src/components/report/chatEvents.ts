// Cầu nối giữa nội dung báo cáo (thuật ngữ, điểm lưu ý) và bong bóng trợ lý: bấm "Hỏi trợ lý" ở
// bất kỳ đâu sẽ mở khung chat với câu hỏi điền sẵn. Không có bong bóng nào lắng nghe thì không làm gì.
export const ASK_CHAT_EVENT = "cvfy:ask-chat";

export function askAssistant(question: string) {
  window.dispatchEvent(new CustomEvent<string>(ASK_CHAT_EVENT, { detail: question }));
}
