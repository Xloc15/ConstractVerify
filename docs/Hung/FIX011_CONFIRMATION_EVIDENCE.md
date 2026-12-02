# FIX011 — Xác nhận số tiền và bằng chứng

Ngày 2026-12-02. Phạm vi Hưng. Không đổi luật, verified, tính lãi hay kết luận tổng.

## Lỗi — nguyên nhân — cách khắc phục

| Lỗi | Nguyên nhân | Thay đổi |
| --- | --- | --- |
| Số–chữ bị báo khác nhau vì dấu chấm | Parser coi dấu câu là từ không hỗ trợ; lỗi parse bị coi là mismatch | Chuẩn hóa dấu câu bao ngoài; lỗi chưa đọc được lưu recovery riêng. Chỉ phát mismatch sau khi đọc thành công và khác số. |
| Phí 0đ được liên kết với thực nhận/lãi | Server chỉ xét trường đích có dữ liệu | Dùng chung linking.valid_link ở preview và confirm: kiểm tra giá trị, loại trường và ngữ cảnh phí. API không thể bỏ qua kiểm tra UI. |
| Phí trả trước hạn 0đ bị hỏi lại | Coverage bỏ qua fee_amount | Bao phủ fee_amount chỉ trong đúng evidence span; không loại toàn bộ các khoản 0 ở các vị trí khác. |
| Tổng lãi đúng số nhưng không có bằng chứng trong trường | DTO chỉ kiểm tra kiểu; quote chỉ nói mức % | Bỏ amount/total_amount tùy chọn không xuất hiện trong bằng chứng của trường kind=rate; giữ tỷ lệ và đánh dấu recovery để đối chiếu. Lịch trả giữ nguồn riêng. |
| Giá trị tài sản thiếu ngữ cảnh khi gọi là gốc | Quote chỉ giữ một dòng định giá | Giữ thêm dòng loại tài sản ngay trước nếu có trong cùng đoạn. |
| UI hiển thị 0.12, term, prepayment và mã lỗi | Dùng thẳng tên/giá trị DTO | Định dạng %, dịch tên và cảnh báo; bổ sung lựa chọn liên kết phí trả trước hạn, hướng dẫn xử lý không phải khoản thu bằng lý do. |

## File

- Sửa backend: extraction/vn_money.py, postprocess.py, coverage.py, semantic_safety.py, adapter.py; confirm/review.py, service.py.
- Thêm backend: confirm/linking.py; tests/modules/extraction/test_fix011.py.
- Sửa frontend: screens/ConfirmScreen.tsx, components/common/DraftEditor.tsx, i18n/intake.ts; tests/draft-editor.spec.tsx.
- Không xóa file hoặc thay schema giao tiếp.

## Cách dùng và giới hạn

- Khởi động lại backend, tải lại frontend, dùng phiên mới. Kết quả extraction/report cũ trong RAM không tự được chạy lại.
- Phí trả trước hạn 0đ có thể liên kết đúng vào trường trả trước hạn. Câu xác nhận các phí khác đều 0đ có thể chọn không phải khoản thu và ghi lý do. Không được liên kết phí vào tiền gốc/tiền thực nhận chỉ vì cùng số.
- Linking là kiểm tra ngữ cảnh thận trọng, không phải bộ hiểu nghĩa hoàn chỉnh. Nếu chưa chứng minh liên kết được, người dùng cần đối chiếu nguồn và chọn cách giải thích phù hợp.
- Chưa thêm multi-evidence cho mỗi thành phần DTO. Tổng lãi chỉ có ở nguồn khác được giữ tại lịch trả; thành phần không được chứng minh trong quote của trường lãi sẽ bị loại và yêu cầu xem lại. Không tự tính tổng tiền trong extraction.
- Parser không tự sửa chữ OCR. Lỗi đọc và mâu thuẫn thực vẫn được giữ để người dùng đối chiếu.

## Bàn giao Lộc

Kết luận safe khi còn observation quan trọng, gộp điều khoản trả trước hạn, loại câu hỏi đã có đáp án, nhãn chiều dòng tiền và mô tả số trang/model đã xem vẫn cần sửa tại phần Lộc. Không coi FIX011 là đã đóng các lỗi đó.

## Kiểm chứng

Toàn bộ backend lượt đầu: 410 passed, 2 cảnh báo serializer đã có. Frontend lượt đầu: 38 passed. Lượt cuối chạy lại test phần Hưng, thêm test API logic, lint và build frontend; xem kết quả bàn giao.

Kết quả cuối: 55 test phần Hưng đạt sau thay đổi cuối; test định dạng frontend 2/2 đạt; TypeScript + Vite build đạt; Ruff và git diff --check đạt. Có 2 cảnh báo serializer đã tồn tại trong test confirm. Không gọi API thật trong đợt sửa này.
