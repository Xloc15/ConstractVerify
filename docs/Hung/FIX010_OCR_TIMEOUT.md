> LƯU TRỮ LỊCH SỬ: luồng OCR local đã ngừng hỗ trợ; xem VISION_XAI_PAGES.md và báo cáo Vision hardening.

# FIX010 — OCR extraction timeout và cảnh báo lóa

Ngày: 2026-12-02. Phạm vi: phần Hưng (ingest, extraction, provider Vision, cấu hình và kiểm thử).

## Nguyên nhân

- OCR đã đọc đủ trang nhưng service vẫn gửi toàn bộ ảnh cùng danh sách dòng OCR trong một yêu cầu. Sáu ảnh khiến yêu cầu Gemini nặng hơn cần thiết.
- Chuỗi VISION_LLM đang chỉ có Gemini; TEXT_LLM có Groq không giúp bước trích xuất.
- httpx.TimeoutException bị gộp, không cho biết Connect/Read/Write/Pool timeout hay thời gian thực tế.
- Cảnh báo lóa đếm pixel trắng trên toàn ảnh; giấy trắng có thể bị coi là lóa.

## Thay đổi và lý do

| File | Nội dung | Lý do |
| --- | --- | --- |
| `modules/extraction/service.py` | Chế độ OCR gửi văn bản có line/clause ID, không gửi lại ảnh; log số trang, đoạn, ký tự OCR, số dòng thiếu tin cậy, thời gian và mã lỗi. | Giảm tải có hệ thống; giữ đầy đủ văn bản và bằng chứng để confirm. Chế độ compact/legacy vẫn gửi ảnh. |
| `modules/extraction/prompts/extract.v3.md` | Nói rõ model chỉ có OCR; không khẳng định đã xem ảnh. | Tránh độ tin cậy giả. |
| `platform/llm/providers/gemini.py` | Log loại timeout, thời gian, số ảnh và kích thước request; chỉ trả metadata an toàn. | Chẩn đoán mạng và provider mà không ghi key/nội dung hợp đồng. |
| `platform/llm/replay.py` | Ghi marker v3 cả khi OCR không gửi ảnh. | Replay tiếp tục nhận đúng schema CompactFacts. |
| `modules/ingest/quality.py` | Phân biệt mảng sáng nổi bật với nền giấy trắng đồng đều. | Giảm cảnh báo lóa giả. |
| `.env.example` và `.env` | Gemini trước, Groq sau trong VISION_LLM. Không đổi key. | Groq dự phòng được cho extraction OCR dạng text-only. |
| `tests/modules/extraction/test_local_ocr.py`, `tests/modules/ingest/test_quality.py` | Test nguồn sáu trang, replay, timeout chuyển Groq, giấy trắng và vùng sáng bất thường. | Bảo vệ luồng mới. |

## Giới hạn và quy tắc giữ nguyên

- Dòng OCR thiếu tin cậy vẫn bị hạ xuống ambiguous; màn Confirm giữ ảnh gốc để người dùng đối chiếu. OCR không đọc nổi trang vẫn báo lỗi, không bỏ trang.
- Không thay luật, rule engine, verified, kết luận pháp lý, hoặc logic tính lãi.
- Timeout bên ngoài vẫn có thể xảy ra. Groq có thể hết quota/từ chối JSON; trường hợp đó cần báo lỗi, không sinh dữ liệu giả. Timeout không chứng minh lượt gọi đầu không bị tính phí.
- Cảnh báo lóa là heuristic. Vùng lóa trên giấy trắng hoàn toàn không thể xác định chắc chắn chỉ từ số pixel trắng; cần đối chiếu chất lượng OCR và ảnh gốc.
- Phải khởi động lại backend sau khi sửa `.env`; tạo phiên upload mới để thấy cảnh báo chất lượng mới.

## Kiểm chứng

Chạy test backend, Ruff và `git diff --check`. Kiểm thử thực với cùng bộ sáu ảnh sau khi khởi động lại backend; kiểm tra metadata log và màn Confirm, không gửi API key/log prompt.
