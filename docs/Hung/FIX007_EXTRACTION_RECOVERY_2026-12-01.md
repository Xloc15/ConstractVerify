# FIX-007 — Sửa lỗi schema/bằng chứng trên nhiều mẫu hợp đồng

Ngày 01/12/2026. Nhánh làm việc `hung/integrate-main-intake`; chưa commit/push/merge.

## Nguyên nhân đã tái hiện

Ảnh người dùng báo mã `e8f2ff370fd6`, bộ VN02. Không có log cũ lưu theo mã này.
Chạy lại đúng 6 ảnh VN02 với Gemini thật tái hiện HTTP 422, mã mới `52ef1685302b`:

- Lượt 1: `fields.interest.value` thiếu `period`, `late_interest` có thuộc tính `method` ngoài schema; `breach_penalty` là found nhưng value null.
- Lượt 2: interest vẫn thiếu `period` dù quote có “20%/năm”. Bộ chuyển đổi từ compact sang DTO kiểm tra toàn khối nên một trường sai làm hỏng toàn bộ hồ sơ.
- Lượt sửa còn chuyển “150% mức lãi suất …” thành rate=1.5, base=principal_stated. Đây là hệ số của mức lãi khác, không phải mức phạt độc lập 150%.
- Cảnh báo nền trắng/vùng sáng là cảnh báo chất lượng riêng, không phải nguyên nhân lỗi schema này.

## Sửa ở cơ chế chung

Không có nhánh điều kiện theo tên VN02, mã dữ liệu hoặc tên file.

| File thêm/sửa | Nội dung và lý do |
|---|---|
| `extraction/value_safety.py` (thêm) | Chỉ chuẩn hóa kỳ lãi khi đúng tỷ lệ phần trăm và đơn vị ghi rõ trong quote; không đoán đơn vị, không tính hệ số. Phát hiện xung đột đơn vị và hệ số lãi không biểu diễn được. |
| `extraction/adapter.py` | Tách hàm lấy bằng chứng dùng chung, giữ kiểm tra ID/trang/chuỗi con; gọi bộ chuẩn hóa trước DTO. |
| `extraction/recovery.py` (thêm) | Sau một lượt sửa, kiểm từng đề xuất: giữ phần hợp lệ; giá trị lỗi thành partial/null; hai giá trị cùng path thành conflicting/null. Quote không xác minh được không được dùng làm sự thật. |
| `extraction/compact_schema.py`, `prompts/extract.v3.md` | Thêm số dòng cho khoản tiền/tín hiệu, làm rõ period bắt buộc, cấm dùng hệ số tương đối thành mức phạt độc lập. |
| `extraction/service.py` | Giữ OCR và toàn bộ trang, chạy đủ kiểm tra cuối. Phí lỗi nhưng có nguồn thành `unaccounted_amounts` với amount=null để bắt người dùng xử lý; không biến thành 0. Phí không có nguồn vẫn bị chặn. |
| `contracts/extraction.py` | Thêm `recovery_issues` có mặc định rỗng: field, issue_codes, page, evidence tùy chọn. Chỉ metadata và bằng chứng đã che PII; không công bố giá trị thất bại. |
| `classify/service.py` | Tín hiệu/tiền tệ/loại tài liệu chưa xác minh không được tự đưa hồ sơ vào phạm vi dân sự. Các căn cứ ngoài phạm vi rõ ràng vẫn được giữ. |
| `aggregate/service.py` | Kết quả đã phục hồi một phần không được chứng nhận SAFE; giữ trạng thái cần kiểm tra. |
| `ConfirmScreen.tsx`, OpenAPI/types | Hiện các mục cần kiểm tra, vẫn yêu cầu thao tác xác nhận của người dùng. Không sửa công thức hay ConfirmedLoanInfo/hash. |
| Test extraction/aggregate/frontend | Thiếu kỳ, đơn vị xung đột, hệ số, câu chứa cả lãi độc lập và hệ số, quote sai, field trùng, phí không rõ, scope, 503, auth/quota/content và UI không tự xác nhận. |

Khi lượt **sửa** gặp HTTP 502/503/504, chỉ được tái dùng phản hồi có cấu trúc của **cùng yêu cầu** trước đó, vẫn chạy recovery/validator và hiển thị cảnh báo. Không dùng fixture thay API thật. Lỗi ngay lần đầu, key/quota/content hoặc không có dữ liệu an toàn vẫn báo lỗi thật.

Luồng giữ nguyên: ingest → extraction → classify → confirm; nhánh clause_analysis song song; rule_engine → aggregate → explain → output_guard. Giữ nguyên ranh giới module, công thức tính tiền/lãi, ngưỡng chất lượng và điều kiện xác minh pháp luật. Thay đổi contracts/aggregate của phần chung cần Lộc review trước merge.

## Kiểm chứng

- **347 backend tests**, **37 frontend tests** đạt; Ruff, build TypeScript/Vite và 5 import contracts đạt. Hai cảnh báo Pydantic fixture và cảnh báo React Router có từ trước.
- **VN02 6 ảnh**: API thật qua upload/extraction/review/confirm/report đều 200; giữ đủ 6 trang, 15 clause. Trường 150% tương đối không được dùng thành số phạt độc lập. Lần chạy extraction tiếp theo cũng đạt.
- **clean + deduction**: hai mẫu giả lập đã điền số chạy API thật đến Report; hash/cache đúng. Kết quả legal_rate vẫn lần lượt `0.119022`, `1.140625`. Đây là quy ước của code hiện tại, không phải một kết luận pháp lý mới.
- Ma trận 14 bộ: **12 bộ đã qua extraction**, giữ đủ trang và bằng chứng là chuỗi con: VN01–VN04, FE01, HC01, HC03, US01–US05. Các mẫu ngoài phạm vi có thể dừng ở thông báo phạm vi; mẫu có phí thiếu còn cần xác nhận.
- **HC02**: trang 4 gần trắng, dấu đỏ rất mờ (đã mở ảnh kiểm tra), bị quality gate chặn. Người dùng cần kiểm tra trang này trước khi bỏ/thay; không tự xóa trang khỏi hồ sơ.
- **FE02**: 15 trang, vượt giới hạn 10 trang/hồ sơ. Không chia thầm một hợp đồng thành các hồ sơ thiếu ngữ cảnh.

Bằng chứng có trước/sau, từng vòng chạy và giới hạn: [FIX007_2026-12-01.json](../../evaluation/results/FIX007_2026-12-01.json).

## Giới hạn còn lại, không được ghi là đã xử lý xong

1. API có thể trả 503 hoặc hết quota. Không thể bảo đảm mọi lần gọi thành công.
2. Một lượt nhánh **clause_analysis của FE01** gặp Gemini 503 rồi Groq 413. Extraction/Confirm đã qua; chưa nghiệm thu phân tích pháp lý đầy đủ của hồ sơ này. Cần kiểm tra giới hạn request/token của model trước khi triển khai batching nhánh điều khoản; không tự cắt mất phần luật hoặc văn bản để làm request qua.
3. 12/14 là kiểm tra khả năng đi tới extraction/Confirm (hoặc out_of_scope), không phải mọi trường đều đúng hay tất cả đã E2E pháp lý. OCR vẫn có thể sai dấu/số; bộ luật vẫn có gate human verification. Chưa chạy ảnh điện thoại mới hay kiểm thử trực tiếp trình duyệt trong đợt này.
4. JSON ngoài không parse được, ảnh không đọc được, hoặc phí không thể xác minh nguồn vẫn dừng rõ ràng; không biến lỗi thành một báo cáo “an toàn”.

## Test trực tiếp lại

Trong terminal backend đang chạy, Ctrl+C rồi:

```powershell
cd C:\Users\hungd\projects\ConstractLegal
.\scripts\run_backend.ps1
```

Terminal khác:

```powershell
cd C:\Users\hungd\projects\ConstractLegal\frontend
npm.cmd run dev
```

Mở `http://localhost:5173/upload`, Ctrl+F5 và tạo **phiên mới**. Chọn đủ trang đúng thứ tự, chọn bên cho vay theo tài liệu (chưa biết thì chọn “Tôi chưa rõ”), đồng ý gửi AI rồi phân tích. Ở Confirm đối chiếu ảnh; giữ trống dữ liệu không có, xử lý khoản tiền chưa giải thích. Chỉ sau xác nhận mới tính/report. Báo cáo “chưa đủ căn cứ” khi thiếu tiền/ngày là kết quả đúng, không phải lỗi chạy.
