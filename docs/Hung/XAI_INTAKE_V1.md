# XAI đầu vào — phần Hưng, đợt 1

Ngày: 2026-12-02. Phạm vi: schema bổ sung, phân loại, xác nhận và UI đầu vào. Không thay luật, verified, tính lãi, pipeline hoặc kết luận tổng của Lộc.

## Nội dung đã triển khai

- `contracts/explanation.py`: nguồn theo extraction_id, giá trị gốc/hiện tại, trạng thái nguồn, đường dẫn thành phần, lịch sử thay đổi và liên kết phiên bản.
- `confirm/provenance.py`: dựng giải thích bằng code, kiểm tra trang/clause/quote; giữ nhiều nguồn ngữ cảnh nếu đã có source_facts tương ứng; không tự tạo câu trích hoặc gọi LLM.
- `ConfirmView.fields[].explanation` và `additional_explanations`: mở nguồn của trường chính và điều kiện khác trước khi xác nhận. `scope_explanations` dùng template của nhánh classify thực sự được chọn.
- `ConfirmedLoanInfo.intake_explanation`: snapshot sau khi xác nhận thành công, gắn extraction_id, confirmed_version/hash và classification_hash. Lịch sử lưu tối đa 200 bản ghi và 1 MB; có cờ rút gọn/thiếu lịch sử cũ.
- UI: “Vì sao có giá trị này?”, mở trang nguồn, nhãn nguồn gốc tách biệt dữ liệu người dùng sửa; lịch sử xác nhận; lý do phân loại. Không hiển thị confidence thành xác suất đúng.
- Khi mở lại phiên, UI lấy dữ liệu confirmed để hiển thị nhưng không tự gửi lại toàn bộ giá trị thành field_overrides. Server cũng giữ nguồn cũ khi nhận override không làm thay đổi giá trị.

## Lỗi / nguy cơ — nguyên nhân — cách xử lý

| Vấn đề | Nguyên nhân | Xử lý |
| --- | --- | --- |
| Câu nguồn cũ đứng cạnh số người dùng sửa | View chỉ có một cặp value/quote | Tách original/current, gắn source=user_edited và nhắc câu gốc không chứng minh giá trị mới |
| Mở lại dữ liệu bị coi là chỉnh sửa | Frontend sao toàn bộ confirmed vào overrides | Chỉ gửi thay đổi thực; server so sánh với baseline trước khi đổi nguồn |
| Preview dùng giá trị trích xuất cũ để liên kết khoản tiền | Chưa lấy giá trị confirmed khi không có override | Preview và confirm dùng cùng hàm chọn giá trị |
| Giải thích thuộc phiên bản khác | Metadata có thể bị ghép sai | Validator kiểm extraction_id/version/hash/classification_hash; preview không sửa lịch sử |
| Lịch sử tăng không giới hạn | Mỗi lần xác nhận bổ sung dữ liệu | Giới hạn số bản ghi/dung lượng và ghi rõ khi rút gọn |
| Người dùng hiểu “khớp nguồn” là “đúng nghĩa” | Trích dẫn tồn tại chưa đủ chứng minh diễn giải | location_checked chỉ xác nhận vị trí; context_only luôn đúng trong đợt 1 |

## Tương thích và điểm bàn giao

`intake_explanation` là metadata, mặc định null cho fixture/caller cũ và bị loại khỏi `ConfirmedLoanInfo.compute_hash()`. Không đổi hash của dữ liệu nghiệp vụ cũ chỉ vì có XAI. Các thành phần cần cache giải thích phải dùng cả version và hash, không chỉ hash; xác nhận lại cùng dữ liệu có thể tăng version nhưng giữ hash.

Không đổi chữ ký hàm pipeline gọi. Metadata đi cùng object confirmed hiện có nên dùng chung vòng đời session, không tạo kho lưu riêng. Không ghi dữ liệu hợp đồng vào log bổ sung. JSON trước/sau trong lịch sử được giữ dưới dạng chuỗi để record frozen không chứa dict/list có thể sửa tại chỗ. Phần quyết định bỏ qua khoản tiền chỉ ghi action/field/cờ đã ghi lý do; không sao chép nội dung lý do tự do vào lịch sử XAI.

OpenAPI và TypeScript được sinh lại cùng schema. Đây là phần mở rộng tương thích dữ liệu cũ, không phải migration cơ sở dữ liệu. Người dùng cần khởi động lại backend, tải lại frontend và tạo phiên mới để test trích xuất mới.

## Giới hạn chưa hoàn thành

- Nhiều nguồn là **ngữ cảnh cấp trường**, chưa có xác minh độc lập từng component. `component_paths` chỉ chỉ ra các thành phần; không chứng minh chúng đúng. Không nới validator trích xuất để chấp nhận số thiếu căn cứ.
- Chưa có dấu vết của từng thao tác chuẩn hóa trong extractor. Giá trị gốc ở XAI là output trích xuất đã qua hậu xử lý, không phải toàn bộ phản hồi thô của model.
- Không lưu tất cả thao tác gõ/chỉnh draft; chỉ lưu thay đổi tại lần xác nhận thành công. Phiên có confirmed từ trước XAI được đánh dấu history_complete=false.
- Chưa tích hợp trace công thức, quyết định luật, retrieval, lý do hạ mức hoặc UI giải thích ReportScreen. Các phần này thuộc Lộc.
- Chưa có knowledge_version, analysis_run_id hay nhật ký mỗi lần fallback trong bundle đầu vào; không dùng bundle này thay cho trace báo cáo hoàn chỉnh.
- Không thay đổi logic kết luận safe/caution, hoặc bổ sung kiến thức luật. Các vấn đề của report cần được Lộc xử lý riêng.
- Không gọi API thật trong đợt triển khai này; chưa đánh giá độ chính xác trên ảnh thật bằng XAI.

## Kiểm thử trực tiếp

1. Khởi động lại backend và frontend; tải hợp đồng tạo phiên mới.
2. Mở “Vì sao có giá trị này?” tại màn Xác nhận: kiểm tra số gốc, số hiện tại, nguồn và nút mở đúng trang.
3. Sửa số tiền theo một ca kiểm thử hợp lệ: giá trị hiện tại đổi, câu gốc giữ nguyên và có nhãn người dùng chỉnh sửa.
4. Xác nhận các mục/cảnh báo bắt buộc; lưu. Mở lịch sử: có bản ghi thay đổi đúng phiên bản.
5. Mở lại màn Xác nhận và lưu lại không sửa: nguồn cũ được giữ, không tạo thêm thay đổi giá trị giả.
6. Với dữ liệu thiếu/ảnh chưa rõ, UI phải nói thiếu/cần kiểm tra; không hiển thị 0 thay cho null hoặc tự khẳng định bằng chứng đúng nghĩa.

## Phần tiếp theo cho Lộc

- Dùng bundle đúng confirmed_version/hash; kết hợp classification và phiên bản knowledge.
- Thu trace tại nơi tính/ra quyết định, không viết một bộ logic đánh giá thứ hai.
- Bổ sung nhiều quote cho ReportFinding, lý do downgrade, khoản tiền bị loại và giới hạn rà soát.
- Không coi `location_checked` hoặc xác nhận của người dùng là chứng nhận pháp lý.
- Hết hạn/xóa phiên phải giữ hành vi xóa toàn bộ confirmed cùng metadata; cache report không được gắn nhầm giải thích của phiên bản khác.

## Kết quả kiểm chứng triển khai — 2026-12-02

- Backend toàn bộ: 429 test passed; còn 2 cảnh báo serializer enum đã tồn tại trước thay đổi.
- Frontend toàn bộ trước lượt bổ sung test cuối: 42 test passed. Sau sửa hiển thị phạm vi đang cập nhật và thêm ca mở lại dữ liệu đã xác nhận, chạy lại hai suite liên quan: 19 test passed (16 upload-confirm, 3 XAI).
- TypeScript và Vite production build sau thay đổi cuối: passed.
- Ruff: passed. Import Linter: 5 hợp đồng kiến trúc được giữ, 0 vi phạm (chạy với PYTHONUTF8=1).
- git diff --check: passed; Git chỉ nhắc chuẩn hóa LF/CRLF ở file TypeScript sinh tự động.
- React Router còn cảnh báo tương thích phiên bản tương lai; không làm test thất bại.
- Chưa chạy API thật hoặc kiểm thử thao tác toàn bộ luồng trên trình duyệt trong đợt này. Kết quả tự động không chứng minh độ chính xác trên mọi hợp đồng.
- Thay đổi đang ở working tree của hung/integrate-main-intake, chưa commit/push trong đợt XAI này.
