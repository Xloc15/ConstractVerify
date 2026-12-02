# Vision + XAI sau review PR #11

Ngày 02/12/2026. Tài liệu vận hành này thay hướng dẫn OCR trước đó. Không cần cài Tesseract.

- `EXTRACTION_TRANSPORT=compact`: mặc định Vision trực tiếp, chờ benchmark trước khi đổi mặc định.
- `EXTRACTION_TRANSPORT=vision_pages`: PDF có lớp chữ đạt kiểm tra dùng trực tiếp; trang ảnh/PDF chữ lỗi gọi Vision theo trang; facts dùng TEXT_LLM và không gửi ảnh.
- Khai báo đầy đủ model ảnh qua `VISION_IMAGE_MODELS=provider:model,...`; không khai model text-only. Chưa khai báo thì vision_pages dừng với lỗi cấu hình rõ ràng.
- `VISION_CONCURRENCY=2` (1–3), `VISION_REQUEST_BUDGET_S=90`, `VISION_REQUEST_MAX_CALLS=0` (tự tính 2*N+2). Có thể ghi đè ngân sách; giá trị này không phải SLA.
- VISION_LLM giữ thứ tự bạn cấu hình. TEXT_LLM mẫu ưu tiên Groq → Gemini → Fosta; cần model và key tương ứng.
- `.env` đang dùng chỉ được chuyển `ocr` cũ sang `compact`; giữ nguyên các khóa và thứ tự model hiện có. Restart backend sau thay đổi.
- Che CCCD/SĐT/số tài khoản trước prompt facts và feedback sửa. Ảnh ở bước Vision vẫn được gửi provider; cần đồng ý của người dùng.
- Cache trang thuộc phiên, không dùng chung giữa tài liệu/người dùng. Thay upload hoặc xóa/TTL sẽ đóng cache và xóa mục đang có; tác vụ đang chạy không được ghi lại cache đã đóng.
- `reader_metrics` ghi model/outcome/ms/prompt_tokens/completion_tokens của attempt; thiếu usage để null. `cache_hit=true` nghĩa metrics là nguồn của lần đọc gốc, không phải request mới. `reader_attempts` chuỗi cũ giữ tương thích.
- Ghi replay mặc định không lưu response. Chỉ khi có cả RECORD_REPLAY=true và REPLAY_SYNTHETIC_ONLY=true mới ghi; chỉ dùng với mẫu giả lập không chứa dữ liệu cá nhân. Replay lịch sử vẫn đọc được nếu schema/prompt phù hợp.
- Không hạ ảnh xuống 1600px trước khi đo số tiền/ngày/lãi. Vẫn dùng chuẩn hóa 2000px hiện có.

Benchmark cần thực hiện trên cùng bộ ảnh với compact và vision_pages: số HTTP request, token thực theo provider, p50/p95, tỷ lệ lỗi từng bước, độ đúng tiền/ngày/lãi. Chưa có số liệu API thật thì không tuyên bố đạt 30 giây hay giảm chi phí.
