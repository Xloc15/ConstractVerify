# Sửa bước 2 — Kiểm tra số liệu (02/12/2026)

## Phạm vi và luồng

Phần Hưng: extraction → classify → confirm → ConfirmedLoanInfo. Đầu ra Report và các công thức, luật pháp lý không đổi. Thay đổi API/storage dùng chung chỉ phục vụ bản nháp xác nhận và metadata cần bàn giao Lộc review.

## Nội dung, nguyên nhân, cách khắc phục

| Nhóm | Nguyên nhân trước đây | Thay đổi |
|---|---|---|
| Mất xác nhận | change() xóa tất cả dấu xác nhận | Chỉ bỏ xác nhận trường/khoản tiền bị chỉnh sửa; giữ mục độc lập. Giá trị suy ra tiếp tục được server kiểm tra và yêu cầu chấp nhận lại khi cần. |
| Mất lựa chọn | Khởi tạo lại quyết định mỗi lần đổi nhánh | Giữ lựa chọn trường, lý do và dữ kiện khoản thu của từng nhánh trong lần mở màn hình. |
| Danh sách biến mất | Xóa ConfirmView khi mỗi request bắt đầu | Giữ danh sách khi đang kiểm tra; khóa xác nhận cuối đến khi nhận đúng phản hồi mới. |
| Ô sửa xa nút Đúng | Hai bộ thẻ riêng | Đặt trình sửa và nút xác nhận trong cùng thẻ số liệu chính, bỏ hiển thị nguồn/giá trị trùng. |
| Thiếu ô | Không sửa được chữ, gốc/lãi hoặc quy tắc | Thêm ô số tiền bằng chữ, phần gốc/lãi từng kỳ và quy tắc định kỳ. Ô lịch trả trống giữ null thay vì biến thành 0. |
| Liên kết sai | Đọc rule.amount thay vì amount_per_installment | Dùng đúng tên schema; quyết định nhập dở không gửi vào review dưới dạng DTO sai. Validator xác nhận cuối vẫn giữ nguyên ràng buộc bắt buộc. |
| Lỗi xuất hiện muộn | Chờ tất cả dấu xác nhận mới kiểm tra sâu | Review chạy kiểm tra sâu sớm, trả issues theo trường và giữ phần dữ liệu còn lại. |
| Cảnh báo cũ | Dùng mâu thuẫn của extraction sau khi sửa | Đối chiếu số/chữ và giá trị hiện tại trong review; parser tiền dùng chung, API cũ vẫn được re-export. |
| Khoản phí bị bỏ sót | Không có đường bổ sung | Thêm khoản thu thủ công với nguồn người dùng, xác nhận dữ kiện trước khi tính; không giả làm câu trích đã xác minh. |
| Phí theo tỷ lệ | Mặc định quyết định amount làm mất kiểu phần trăm | Thêm kiểu khoản thu, tỷ lệ và cơ sở vào MoneyItemDecision; code quy đổi tiền và yêu cầu xác nhận suy ra. |
| Tỷ lệ khó nhập | Nhập 0.12 nhưng hiển thị 12% | Ô nhập phần trăm, chuyển về chuỗi tỷ lệ chuẩn gửi backend; hỗ trợ dấu phẩy khi nhập. |
| Ngoài phạm vi bị kẹt | Review ném lỗi trước khi có thể lưu phân loại | Preview ngoài phạm vi trả trạng thái rõ ràng; confirm ghi nhận phân loại và báo cáo lý do. |
| Không mở nguồn mobile | Chỉ đổi số trang trong cột đang ẩn | Nút nguồn mở cột và chuyển trang; ảnh lỗi có trạng thái thử lại. |
| Mất dữ liệu khi reload | Chỉ có state frontend | PUT confirm/draft lưu bản đang làm trong RAM phiên, CAS theo draft_revision và based_on_version. Snapshot trả draft/saved_edits để khôi phục. Upload mới xóa bản nháp cũ. |
| Mạng / gửi lặp | Request không có giới hạn chờ và có thể sửa khi gửi | Timeout cho confirm/review; khóa khu vực nhập lúc lưu; cho đối chiếu bản server khi timeout/xung đột; không tự retry mutation. |

## Cách sử dụng bước 2

1. Đọc thẻ, mở trang nguồn nếu cần.
2. Bấm Sửa, nhập và Lưu để áp dụng trên màn hình. Nút Lưu này chưa phải lưu bản nháp lên server.
3. Bấm Đúng hoặc xác nhận chưa có thông tin. Sửa mục khác độc lập không làm mất dấu này.
4. Với số tiền chưa rõ, chọn cách xử lý và hoàn thành phần mở ra; liên kết phải khớp giá trị và bản chất.
5. Với khoản thu riêng, đi tới thẻ khoản thu và xác nhận người trả/nhận, khấu trừ, thời điểm và dữ kiện liên quan.
6. Dùng Lưu bản nháp trong phiên trước khi reload/rời trang; dữ liệu chỉ tồn tại trong TTL phiên.
7. Xử lý thông báo lỗi, xem giá trị suy ra và xác nhận. Đánh dấu đã kiểm tra, bấm Xác nhận dữ liệu rồi xem báo cáo.

## Kiểm thử

- Frontend: 52 test qua; production build qua.
- Backend: toàn suite được chạy; các lỗi tìm được trong quá trình triển khai đã được sửa và kiểm tra lại. Kết quả cuối xem phần bổ sung bên dưới.
- Ruff và 5 quy tắc import-linter được kiểm tra.
- Browser workspace: upload/confirm/report tại 1440, 1024, 768, 390px; không tràn ngang hay pageerror trong fixture.
- Browser confirmation-check: giữ xác nhận độc lập; giữ lựa chọn/lý do khi đổi nhánh; không gửi liên kết nhập dở; bản nháp qua reload; mở nguồn ở mobile.
- API integration: CAS bản nháp, phục hồi snapshot, xóa draft khi confirm; ngoài phạm vi; khoản phí người dùng được tính vào báo cáo.
- Không gọi API AI thật trong đợt này.

## Giới hạn vận hành cần biết

- Bản nháp chỉ được lưu lên server khi bấm Lưu bản nháp trong phiên. Dữ liệu đang gõ trong editor chưa bấm Lưu và nhánh đang không sử dụng chỉ được giữ trong lần mở màn hình; không hứa khôi phục phần đó sau reload.
- Phân loại khoản tiền, đánh giá pháp luật và chất lượng Vision tiếp tục phụ thuộc dữ liệu thực tế. Kết quả kiểm thử offline không chứng minh mọi ảnh/model luôn thành công.
- Số mục bắt buộc tuân theo bộ trường chính và khoản tiền của confirm hiện có; các điều kiện khác vẫn cần người dùng rà soát trước xác nhận tổng.
- Bộ chọn cách nhập lịch trả giữ bản nháp của từng cách trong lần mở editor. Khi đóng/reload chỉ cách đã áp dụng được lưu.
- Schema bổ sung là additive; frontend/backend phải chạy cùng phiên bản và sinh lại types từ OpenAPI. Không thay enum kết luận pháp lý hay verified.

## Chạy kiểm tra hồi quy

Frontend: npm.cmd test; npm.cmd run build.
Backend (tại backend): .\.venv\Scripts\python.exe -m pytest -q.
Browser: chạy Vite cổng 5175 rồi node tests/browser/confirmation-check.cjs và node tests/browser/workspace-check.cjs. Browser dùng fixture, không tiêu thụ API.

## Kết quả kiểm tra cuối

Toàn bộ backend: 448 test qua, 1 test draft có giả định sai revision ban đầu sau upload; đã sửa test lấy revision từ snapshot. Chạy lại nhóm liên quan: 46/46 qua, gồm test draft đó. Frontend 52/52 qua, build qua. Ruff đạt; import-linter 5/5 đạt. Hai cảnh báo serializer trong fixture fee đã có từ trước. Browser workspace và confirmation-check đều đạt.
