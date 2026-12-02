# Groq dự phòng cho văn bản

Đã cấu hình TEXT_LLM theo thứ tự Gemini native → groq:openai/gpt-oss-120b.
VISION_LLM vẫn giữ Gemini; OCR cục bộ không thay đổi. Groq chỉ nhận văn bản/điều khoản
và các chunk luật của bước phân tích, không nhận bộ ảnh ở bước extraction.
EXPLAIN_USE_LLM giữ cấu hình hiện có; không tự bật thêm lượt gọi giải thích.

## Thao tác của Hưng
1. Mở `.env` ở gốc project, điền `GROQ_API_KEY=...` rồi lưu (Ctrl+S).
2. Không điền key thật vào `.env.example`; file này được Git theo dõi.
3. Kiểm tra riêng bằng `backend\.venv\Scripts\python.exe scripts\check_groq.py`.
   Lệnh này gọi một request nhỏ, tiêu thụ quota, không gửi hợp đồng và không in key.
4. Ctrl+C terminal backend rồi chạy lại `.\scripts\run_backend.ps1`.

Không có key Groq: factory bỏ qua mục Groq, Gemini vẫn hoạt động. Có key: startup
log TEXT liệt kê cả hai provider. Khi Gemini gặp lỗi dịch vụ/quota, chuỗi có thể
chuyển sang Groq; lúc đó nội dung hợp đồng được gửi đến Groq. RECITATION và content
refusal không tự chuyển hãng. Xác thực JSON và trích dẫn vẫn được giữ nguyên.

## Giới hạn
Chuẩn bị cấu hình không chứng minh key có quyền gọi model. Cần chạy smoke check
sau khi điền key, rồi test hợp đồng thực tế. Hạn mức free của Groq theo số request
và token; hợp đồng dài kèm kho luật có thể vượt hạn mức. Không tự nâng gói/nạp tiền.

Nguồn: https://console.groq.com/docs/models
Hạn mức: https://console.groq.com/docs/rate-limits
JSON: https://console.groq.com/docs/structured-outputs
