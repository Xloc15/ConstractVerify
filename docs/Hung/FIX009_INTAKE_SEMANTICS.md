# FIX009 — Bảo toàn dữ kiện đầu vào và bàn giao cấu trúc tài liệu

Ngày: 01/12/2026. Phạm vi triển khai: Hưng theo ConstractVerify_Phan_cong.md.

## Các thay đổi đã thực hiện

| Nội dung | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Phí 0 đồng/0% | Kiểu phí có số không đồng nghĩa có khoản thu dương; cách diễn đạt “bằng 0” bị bỏ sót | Chuẩn hóa dữ kiện số 0 tại extraction và confirm thành fee_kind=none, giữ nguyên giá trị 0 và nguồn; phí dương được giữ |
| Phí không đề cập | Model có thể trả none dù nguồn không miễn phí | Hạ về unknown/partial khi không có bằng chứng; không tạo số 0 |
| Lãi thỏa thuận cạnh chú thích luật | Kiểm tra “không vượt quá” phủ toàn đoạn, xóa cả lãi thỏa thuận | Giữ tỷ lệ được gắn rõ với “lãi suất vay: / là”; chú thích đơn thuần không được chuyển thành lãi thỏa thuận |
| Hai ô ký cùng một nhãn | Có quote không chứng minh có ô ký của hai vai trò | Hạ dữ kiện cả hai ô present về conflicting nếu các nhãn đại diện được đọc đều cùng một bên; giữ nguồn và recovery issue |
| Quy tắc trả nợ chưa đủ lịch | Mẫu câu nhận diện quá hẹp | Giữ thêm diễn đạt trả lại tiền theo ngày đến hạn thành partial/null, không tự lập lịch |
| Cấu trúc xuyên trang | Các module sau thiếu quan hệ dòng/Điều/khoản/chủ thể | Bổ sung source_units có trang, dòng, vai trò, nhãn bên, Điều/khoản, số dẫn chiếu và dấu chọn nhánh; không sửa clauses |
| Kỳ hạn/ngày còn thiếu | Giá trị typed null che phần chữ đã đọc | Bổ sung source_facts giữ đoạn gốc cho kỳ hạn/ngày còn trống; hiển thị tại ConfirmScreen |
| Kế hoạch giải ngân | ConfirmedLoanInfo chỉ có một ngày giải ngân | Giữ kế hoạch ở source_facts; chặn tính toán nếu chưa biểu diễn được hoặc chưa biết số đợt; một đợt có số rõ vẫn được xử lý |
| Loại bên cho vay đã đọc nhưng chưa xác nhận | scope=needs_verification dễ bị hiểu là model không đọc được | Màn Xác nhận trình bày loại tài liệu khai báo và yêu cầu người dùng xác nhận; giữ bảng phân loại hiện tại |

## File thêm

- backend/app/contracts/document_structure.py: SourceUnit, SourceFact.
- backend/app/contracts/prepayment.py: chuẩn hóa literal dùng chung, không chứa ngưỡng luật.
- backend/app/modules/extraction/structure.py: tạo cấu trúc từ văn bản đã che PII.
- backend/app/modules/extraction/semantic_safety.py: kiểm chứng dữ kiện sau mapping cho cả transport cũ và compact.
- backend/tests/modules/extraction/test_intake_semantics.py: phản ví dụ và test xuyên confirm → rule_engine.

## File sửa trong đợt này

- backend/app/contracts/extraction.py: hai danh sách metadata mặc định rỗng; giữ tương thích dữ liệu cũ.
- backend/app/modules/extraction/adapter.py: phí 0, thông tin lãi thỏa thuận.
- backend/app/modules/extraction/context.py: ngữ cảnh trả nợ.
- backend/app/modules/extraction/postprocess.py: xây cấu trúc và kiểm chứng trước missing/coverage.
- backend/app/modules/extraction/service.py: nối recovery issues, không ghi đè vấn đề do hậu xử lý phát hiện.
- backend/app/modules/confirm/service.py: chuẩn hóa chỉnh sửa phí 0 và bảo vệ kế hoạch giải ngân.
- frontend/src/screens/ConfirmScreen.tsx: dữ kiện một phần và giải thích phạm vi xác nhận.
- frontend/src/api/types.gen.ts: sinh lại từ OpenAPI offline.
- frontend/tests/upload-confirm.spec.tsx: test dữ kiện một phần và loại bên khai báo.

Không xóa file. Không sửa .env, key, ngưỡng luật, verified hoặc PDF nguồn. Không commit/push.

## Kiểm thử

- Backend toàn bộ: 392 passed, 2 cảnh báo enum đã có ở test_deductions (không phát sinh từ FIX009).
- Frontend: 38 passed; cảnh báo React Router hiện có.
- Frontend TypeScript + Vite build: đạt.
- Ruff toàn bộ app/tests: đạt.
- PDF TEST-001 kiểm tra offline: 6 trang, không lỗi lớp chữ theo checker hiện tại; 177 source_units; mọi evidence là chuỗi con đúng trang; nhận diện 5 dòng nhánh không áp dụng.
- Không gọi API/LLM thật. Không khẳng định đã có output mới của hai ca qua provider thật.

Artifact test: workspace lab02-binary-classification/audit/fix009_final.xml, fix009_final.log, fix009_frontend.log.
Bản gốc các file ở bước áp dụng đầu được lưu tại audit/fix009_before trong workspace đó.

## Phần cần Lộc tích hợp và giới hạn còn lại

1. source_units/source_facts là dữ liệu bàn giao. clause_analysis/source_notes hiện chưa dùng cấu trúc mới, nên phân nhóm/chủ thể/nhánh trên REPORT chưa được sửa bởi đợt này.
2. Rule prepayment ở checks.py vẫn có lỗi nếu nhận trực tiếp ConfirmedLoanInfo do nguồn khác tạo với fee_kind=fixed_amount/fee_rate nhưng giá trị 0. Luồng extraction → confirm đã chuẩn hóa, có test; Lộc cần thêm điều kiện giá trị và kiểm tra chứng cứ trong rule. Không xem chuẩn hóa đầu vào là thay thế cho kiểm tra rule.
3. Tổng hợp phí 0 + ngày báo trước + cách tính lãi xuyên điều khoản, câu hỏi thừa về bảo đảm, phủ định của recall_purpose, kiểm tra dẫn chiếu nội bộ và chủ thể trả lãi vẫn thuộc clause_analysis/aggregate/output_guard của Lộc.
4. Không tự suy ra rằng giữ số Điều và references nghĩa là đã chứng minh nội dung dẫn chiếu phù hợp. Không tự gán quan hệ khi thiếu định nghĩa.
5. Kiểm tra ô ký hiện xử lý mâu thuẫn nhãn đại diện lặp, chưa phải nhận diện mọi bố cục bảng ký hoặc OCR mất nhãn.
6. Kỳ hạn/ngày thiếu được giữ bằng chứng, chưa mở rộng typed value thành ngày không đầy đủ hoặc tự chọn phần chữ khi số/chữ mâu thuẫn.
7. Nhiều đợt giải ngân cần schema dòng giải ngân, cách tính và UI do hai người thống nhất; hiện chặn tính thay vì ép một đợt. Không hỗ trợ đủ mọi dòng tiền.
8. Chưa xây bộ đánh giá ảnh chụp độc lập với đáp án người duyệt, chưa calibrate OCR/CV và chưa kiểm chứng output LLM thật của VN02/TEST-001 sau sửa.

## Test lại

Khởi động lại backend để nạp code, tải lại frontend, tạo phiên mới. Với mẫu trống, kết quả thiếu dữ liệu tính lãi vẫn hợp lệ. Với TEST-001, đối chiếu phí bằng 0 ở ConfirmScreen rồi xác nhận. Không tái sử dụng báo cáo phiên cũ để đánh giá thay đổi.
Lưu extraction, confirmed, report cùng cấu hình model (không key) để review bước đầu tạo sai lệch. Báo cáo vẫn có thể chứa các ghi chú chưa được tổng hợp do các mục bàn giao cho Lộc ở trên.
