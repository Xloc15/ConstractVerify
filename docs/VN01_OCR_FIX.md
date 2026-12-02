> LƯU TRỮ LỊCH SỬ: luồng OCR local đã ngừng hỗ trợ; xem VISION_XAI_PAGES.md và báo cáo Vision hardening.

# Sửa lỗi VN01 và OCR + Vision v3 — 01/12/2026

## Nguyên nhân đã tái hiện
VN01 là mẫu hợp đồng iLAW trống 6 trang, không phải văn bản quy phạm pháp luật.
Prompt v2 yêu cầu Vision LLM sao chép toàn văn. Gemini trả HTTP 200,
finishReason=RECITATION và không trả nội dung; provider cũ gộp thành lỗi JSON chung.
Tăng token/retry không giải quyết nguyên nhân này.

## Thiết kế và ranh giới
`ingest → extraction (OCR từng trang + Vision trích dữ kiện) → classify → confirm →
rule_engine || clause_analysis → aggregate → explain → output_guard → Report`.
OCR chạy CPU cục bộ bằng RapidOCR 3.10.0, PP-OCRv5 Latin/ONNX Runtime. Model nằm
trong backend/.cache/ocr (gitignored); tải model không gửi ảnh hợp đồng ra ngoài.
Vision vẫn nhận ảnh + OCR theo consent hiện tại. Không thêm provider dự phòng.
Code giữ clauses và cấp số trang/ID; model chỉ trả CompactFacts. Adapter ghép trở
lại ExtractionResult cũ, giữ nguyên ConfirmedLoanInfo và toàn bộ rule pháp lý.

Không biến refusal thành retry sang hãng khác. RECITATION và content-block có mã
riêng; log chỉ giữ enum, trace_id và độ dài, không ghi response hoặc key. V3 là luồng
đọc hợp đồng bình thường, không sửa cài đặt an toàn để vượt giới hạn provider.

OCR không đọc được một trang thì báo đúng trang, không bỏ trang rồi trả thành công.
Trường có dẫn chứng trùng dòng OCR độ tin cậy thấp bị hạ ambiguous để người dùng
kiểm tra. Không sửa số tiền bằng suy đoán. Quote phải khớp nguyên văn; vẫn có tối đa
một lượt sửa schema/bằng chứng. PDF/ảnh đều qua cùng PageSet. Cache replay có marker
v3, cache v1/v2 vẫn đọc bằng luồng cũ. OCR v3 replay cần model OCR cục bộ tương ứng.

## Phân công
OCR, prompt, adapter, provider và test extraction thuộc Hưng. Các điểm nối factory,
replay và thông báo ReportScreen dùng chung cần Lộc review. Không thay verified,
trần luật, công thức lãi, hoặc quy tắc phân loại để ép kết quả xanh.

## Chạy lại
1. Ctrl+C tại terminal backend hiện tại.
2. Tại gốc repo: `.\scripts\run_backend.ps1`; kiểm tra `Extraction transport: ocr`.
3. Giữ frontend đang chạy; Ctrl+F5 tại http://127.0.0.1:5173/upload.
4. Chọn đủ 6 ảnh VN01 đúng thứ tự. Bên cho vay chưa điền: chọn Tôi chưa rõ.
5. Phân tích; xem đủ 6 trang. Xác nhận “chưa có thông tin” cho trường trống, không
   nhập tiền/ngày giả để mở báo cáo. Sau đó xác nhận và xem báo cáo.

Không có số liệu vẫn chạy nhánh điều khoản. Kết luận tổng chưa đủ căn cứ không có
nghĩa là bỏ qua rà soát; số phát hiện phụ thuộc nội dung và căn cứ hiện có, không
phải mẫu nào cũng phải có phát hiện. MVP chưa chứng nhận toàn bộ hợp đồng hợp pháp.

## Kiểm chứng
Kết quả real API: evaluation/results/vn01_ocr_http_2026-12-01.json.
Script chẩn đoán cũ ghi RECITATION; luồng OCR v3 ghi STOP và đủ trang.
Unit tests kiểm tra mẫu trống, dẫn chứng sai, trang không đọc được, độ tin cậy OCR,
record/replay, cấu hình thiếu key và không fallback qua vendor khi refusal.

## Giới hạn
- VN01 là tài liệu công khai để kiểm thử, chưa phải gold benchmark độc lập.
- OCR có thể sai dấu/số, nét viết tay, thứ tự cột. Người dùng phải đối chiếu ảnh.
- OCR 6 trang mất khoảng 45–65 giây trên máy này; chưa đạt mục tiêu 30 giây cho mọi hồ sơ.
- 10 trang/10 MiB là giới hạn upload, không bảo đảm mọi tài liệu đều đọc được.
- Quota, timeout, 503 hoặc content refusal từ provider vẫn có thể xảy ra.
- Kho luật chưa được người có chuyên môn duyệt; không tự bật verified=true.

Nguồn model: https://rapidai.github.io/RapidOCRDocs/main/en/model_list/
Gemini finishReason: https://ai.google.dev/api/generate-content#FinishReason


## Kết quả bản cuối
- 278 backend tests pass; 2 warning serializer từ fixture cũ của confirm.
- 29 frontend tests pass; TypeScript/Vite build pass.
- Ruff, git diff --check, pip check pass; import-linter 5 kept / 0 broken.
- Real HTTP: VN01 6/6 trang → confirm → report 200; rule_engine và clause_analysis ok.
  Mẫu trống giữ null tiền/ngày, kết luận insufficient; không có phát hiện pháp lý có
  trích dẫn trong lượt này, không phải chứng nhận hợp pháp.
- Real HTTP: case01_clean → safe, thực nhận 10.000.000, tổng trả 10.300.000;
  case02_deduction → high_risk, thực nhận sau xác nhận suy ra 8.000.000, tổng trả 10.300.000.
- Test riêng bảo đảm finding điều khoản có căn cứ vẫn giữ khi legal_rate=null.
- Chưa tự động thao tác trình duyệt; HTTP thực và frontend component tests đã chạy.
- Toàn bộ test API dùng Gemini native đã cấu hình, không dùng fake để thay kết quả thật.

Script tái chạy: `evaluation/verify_ocr_flow.py --help`. Chỉ dùng VN01 công khai
và dev fixtures tương ứng: script có thao tác xác nhận giả lập cho dữ liệu kiểm thử,
không sử dụng để tự xác nhận hợp đồng giao dịch thật. Có tiêu thụ quota API.


## Cập nhật sau review ngày 01/12/2026

Kết quả và mô tả OCR phía trên là đợt sửa đầu, không phải nghiệm thu độ đúng nội dung. Review tiếp theo thay recognizer Latin bằng PP-OCRv6 small `vi`, giữ trạng thái dữ liệu chi tiết, dẫn chứng theo dòng và nhận xét độc lập với tính lãi. VN01 vẫn có lỗi OCR nên báo cáo phải là rà soát một phần. Xem [báo cáo mới](Hung/VN01_REVIEW_2026-12-01.md); không suy từ các số test cũ rằng đã phát hiện đủ các vấn đề pháp lý.
