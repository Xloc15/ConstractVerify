# Vision + XAI theo trang — triển khai phần Hưng

Ngày 2026-12-02. Trạng thái: triển khai chế độ tùy chọn `vision_pages`; chưa nghiệm thu API thật, độ chính xác hay NFR 30 giây.

## Luồng

Upload → ingest chuẩn hóa ảnh → Vision đọc từng trang → ghép nguyên văn theo thứ tự
→ LLM trích xuất CompactFacts từ toàn bộ văn bản → adapter/postprocess/semantic_safety/coverage
→ ExtractionResult → classify → confirm + XAI → phần tính toán, luật và báo cáo hiện có.

Mỗi trang gửi một ảnh. Prompt đọc không tính số hoặc kết luận luật; giữ phủ định, số, ô trống,
lựa chọn và cấu trúc bảng. Bước facts nhận toàn văn, không gửi lại ảnh và không chép lại clauses.
Không nối câu bằng suy đoán; điều khoản xuyên trang giữ nguyên các phần nguồn, ngữ cảnh cả hồ sơ
được cung cấp cho trích xuất. Nguồn cấp trường chưa có xác minh độc lập cho từng component.

## Thay đổi và lý do

| Vấn đề | Khắc phục |
| --- | --- |
| Gửi nhiều ảnh và toàn bộ dữ kiện trong một phản hồi dài | Tách đọc trang khỏi trích xuất dữ kiện; tối đa hai lượt sửa schema mỗi bước |
| Lỗi đọc trang có thể bị bỏ qua | Trang trắng/không đọc được trả lỗi kèm số trang, không dựng báo cáo đầy đủ |
| Lẫn OCR với Vision trên UI | Thêm method=vision; ghi reader_model/prompt/hash ảnh/các lần thử theo trang |
| Quote khớp văn bản bị hiểu là đọc đúng ảnh | Gắn VISION_TRANSCRIPTION_UNVERIFIED; XAI ghi rõ phải đối chiếu ảnh |
| Nguồn mơ hồ bị coi found | Hạ trường chạm block không rõ về ambiguous qua kiểm tra chung |
| Retry/fallback cộng dồn | Ngân sách context-local, tối đa lượt gọi provider và kiểm thời gian giữa các lần gọi; tắt SDK retry ở nhánh mới |
| PII che nhầm chuỗi số trong hash ảnh | Chỉ redact raw_text/uncertain_lines; giữ digest/model kỹ thuật; hash văn bản tính lại sau che |
| Replay nhầm ảnh/chế độ | Marker v4 cho transport mới; khóa vẫn chứa hash từng ảnh và prompt/schema/feedback |

## Ranh giới và tương thích

- Giữ chữ ký run và module boundary. Contracts chỉ thêm default; enum method mở rộng cần backend/frontend cùng PR.
- Không sửa rules.yaml, verified, công thức tính, quyết định khoản phí hoặc điều kiện ra kết luận.
- Metadata nguồn không đổi hash ConfirmedLoanInfo. FieldExplanation giữ cảnh báo ngữ cảnh, không chứng nhận pháp lý.
- Giữ ocr/compact/legacy và request OCR cũ để replay không đổi chỉ vì thêm nhánh mới.
- Chạm file chung tối thiểu: config/factory (chọn transport, truyền cấu hình), fallback/budget/replay;
  ReportScreen chỉ đổi nhãn phương pháp đọc. Lộc cần review các điểm này theo phân công.
- Không xóa hoặc gỡ dependency OCR trên máy đang chạy. `requirements-vision.txt` là cách cài pip không có Tesseract;
  `uv sync` vẫn giữ cấu hình cài đặt cũ. Backend vẫn cần Python và thư viện ảnh/PDF.
- Các metadata và văn bản nằm trong session hiện có, theo vòng đời TTL/xóa. RECORD_REPLAY vẫn là chế độ lưu riêng
  như trước, có thể chứa nội dung nhạy cảm; không bật ghi replay cho tài liệu thật nếu chưa có chính sách xóa riêng.

## Bật kiểm thử

Không sao chép đè .env bằng .env.example; không đặt key thật trong .env.example.

1. Chạy từ gốc repo: `backend\.venv\Scripts\python.exe scripts\check_vision_pages.py` (offline).
2. Khi chấp nhận tiêu thụ quota/phí: thêm `--live` để thử ảnh tổng hợp nhỏ với từng entry VISION_LLM.
   Script không gửi hợp đồng, không in key. Probe đạt chỉ chứng minh đọc ảnh nhỏ và trả JSON; không chứng minh độ chính xác hợp đồng.
3. Trong .env đặt `EXTRACTION_TRANSPORT=vision_pages`, `LLM_PROVIDER=real`, `EXTRACTION_MODE=real`.
4. `VISION_IMAGE_MODELS` chứa đúng các `provider:model` đã probe, ngăn bỏ sót model chỉ đọc chữ trong chuỗi.
   Đây là khai báo operator, không phải kiểm định tự động; startup không gọi API. Nếu một entry không hỗ trợ ảnh,
   chọn model Vision tương ứng hoặc bỏ entry đó khỏi VISION_LLM. Giữ thứ tự Fosta → Gemini → Groq cho các entry phù hợp.
5. `VISION_REQUEST_BUDGET_S=300`, `VISION_REQUEST_MAX_CALLS=26` là mặc định; timeout provider vẫn áp dụng.
6. Khởi động lại `scripts\run_backend.ps1`; frontend `cd frontend`, `npm.cmd run dev`.
7. Tạo phiên mới, thử ảnh 1 trang rồi hồ sơ nhiều trang, sửa một trường và mở XAI đối chiếu giá trị/trang/lịch sử.
8. Quay lại bằng `EXTRACTION_TRANSPORT=ocr` và restart; giữ nguyên key/cấu hình OCR cũ.

## Giới hạn cần đo và tiếp tục

- Ngân sách đếm lời gọi provider, không phải mọi HTTP trao đổi nội bộ (adapter có thể thương lượng schema).
  Deadline kiểm trước provider và sau toàn luồng, không hủy được HTTP đang chờ; thời gian có thể vượt bởi một lượt timeout.
- Đọc trang tuần tự nhằm tránh quota/concurrency và giữ source ổn định. Tăng parallel chỉ sau benchmark.
- Giới hạn 20.000 ký tự/trang, 100.000 ký tự/hồ sơ; ảnh tối đa theo ingest 10 trang/10 MiB hiện có.
  Trang quá dài/schema lỗi báo có kiểm soát, chưa tự crop/tile; chưa hỗ trợ bỏ qua trang trắng.
- Không phát hiện chắc chắn việc model bỏ sót chữ nếu kết quả vẫn có vẻ hợp lệ. Phải đánh giá trên đáp án độc lập,
  ảnh chụp nghiêng/lóa/thiếu sáng và chữ viết tay. Cảnh báo chất lượng không chứng minh ảnh bị mất chữ.
- Nguồn Vision có thể sai; không có saliency/SHAP/bbox chính xác hay kiểm chứng độc lập tự động với ảnh.
- XAI phép tính/luật/output_guard vẫn thuộc Lộc, không được coi phần này là XAI toàn hệ thống.
- Chưa tự động gửi lại ảnh của trường mơ hồ; giữ ambiguous và người dùng đối chiếu để tránh thêm lời gọi thiếu kiểm soát.
- Chưa có cache đọc trang để resume khi một trang sau lỗi; retry extraction đọc lại hồ sơ hiện tại,
  không dùng dữ liệu khác để làm kết quả giả. Replay là chế độ chọn rõ ràng.
- Các mục tiêu Rule (trích xuất >=90%, 1–3 trang <=30 giây, recall/báo oan/grounding) cần đo bằng API thật;
  không suy ra từ test giả lập. Chỉ đổi mặc định sau khi đạt tiêu chí và Lộc duyệt tích hợp.


## Kiểm chứng ngày 2026-12-02

- Backend toàn bộ: **446 passed**, 2 cảnh báo serializer enum đã tồn tại.
- Frontend toàn bộ: **43 passed** trước khi thêm ca nhãn Vision cuối; chạy lại suite XAI sau ca mới: **4 passed**.
- TypeScript/Vite production build: passed. Ruff app/test mới/script probe: passed.
- Import Linter: 117 file, 322 dependency; **5 quy tắc đạt, 0 vi phạm**.
- git diff --check: passed (Git nhắc LF/CRLF ở type tự sinh).
- Kiểm tra cấu hình offline chạy được, không gọi API. Key có mặt không chứng minh model hỗ trợ ảnh.
- Chưa gọi probe --live, chưa đánh giá ảnh thật, độ chính xác tài liệu hoặc tốc độ NFR.
- Chưa đổi .env hoặc luồng mặc định đang chạy. Đợt Vision được đóng commit riêng; xem [báo cáo phát hành](BAO_CAO_VISION_XAI_2026-12-02.md).

Các ca mới gồm: dữ kiện sạch/khấu trừ/thiếu dữ liệu; không gọi OCR local; provider thực đọc;
giới hạn gọi và reset context; trang không đọc được; đúng thứ tự/văn bản 1/3/6/10 trang;
sửa JSON có giới hạn; replay đổi ảnh không dùng nhầm cache; nguồn không rõ hạ trạng thái;
XAI giữ nguồn Vision và hash ảnh không bị che nhầm.
