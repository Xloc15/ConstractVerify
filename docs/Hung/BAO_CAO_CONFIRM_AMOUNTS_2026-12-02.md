# Xác nhận khoản tiền chưa giải thích — 02/12/2026

## Hiện tượng và nguyên nhân

TEST-001 đã qua trích xuất; màn xác nhận còn hai khoản chưa được xử lý hợp lệ.
Đánh dấu ô xác nhận cuối trang không thay thế quyết định cho từng khoản.
Nội dung người dùng gửi không lưu đầy đủ giá trị option đang chọn, nên không thể
khẳng định họ đã chọn trường đích nào. Có thể xác nhận: backend đang từ chối
ít nhất một liên kết không khớp; u1/u2 vẫn nằm trong pending.

- u1: số gốc nhắc lại trong công thức lãi. Có thể liên kết với gốc ghi giấy khi
  số tiền khớp và người dùng xác nhận đúng ngữ cảnh; không tạo khoản thu mới.
- u2: đoạn ghi phí bằng 0. Cần quyết định không phát sinh nghĩa vụ trả và lý do;
  không gán vào tiền thực nhận hoặc tiền lãi để vượt bước xác nhận.
- Review sinh thông báo chung từng khoản, sau đó kiểm tra cuối sinh thêm lỗi
  không có field: thông báo trùng, khó tìm thao tác cần làm.
- Recovery của tiền lãi tùy chọn có evidence.page nhưng page cấp trên null;
  UI báo chưa xác minh vị trí thay vì chỉ ra trang nguồn cần đối chiếu.
- Khi thay đổi quyết định khoản tiền, state cũ giữ xác nhận số liệu suy ra;
  cần yêu cầu kiểm tra lại các giá trị phụ thuộc sau thay đổi.

## Thay đổi

| File | Nội dung / lý do |
|---|---|
| backend/app/modules/confirm/review.py | Lỗi riêng cho chưa chọn, thiếu lý do, liên kết sai; kèm ID khoản và danh sách trường vượt kiểm tra valid_link hiện hành |
| backend/app/modules/confirm/service.py | Gắn field vào lỗi liên kết/lý do; không lặp lại lỗi đã có cho cùng field |
| backend/app/modules/confirm/linking.py | So từ khóa phí theo biên từ, tránh khớp một phần từ; giữ kiểm tra số tiền và loại khoản |
| frontend/src/screens/ConfirmScreen.tsx | Thông báo ngay tại khoản; nút chọn trường phù hợp do server trả; nút xác nhận phí 0 có lý do do người dùng chủ động chọn; trạng thái đã xử lý; mở trang nguồn; phân biệt checkbox cuối trang với quyết định từng khoản |
| frontend/src/components/confirm/confirmationState.ts | Quyết định khoản tiền thay đổi thì xóa xác nhận suy ra/cảnh báo phụ thuộc, giữ xác nhận trường không đổi |
| tests backend/frontend | Hồi quy chọn sai/chọn đúng, phí 0, không tự xác nhận, tới báo cáo và hash đúng |

Không thay đổi rules.yaml, verified, công thức lãi, phân loại pháp lý hoặc module
ra báo cáo của Lộc. Không tự xóa unaccounted_amounts và không tự xác nhận thay người dùng.
Gợi ý liên kết chỉ phản ánh kiểm tra code hiện hành; người dùng vẫn phải đối chiếu bản chất.
Không hardcode TEST-001/u1/u2 hoặc số tiền cụ thể trong source ứng dụng.

## Kiểm chứng

- Backend confirm: 39 passed; có 2 cảnh báo serializer của fixture tỷ lệ phí đã tồn tại.
- Test hồi quy xác nhận + HTTP full-flow: 28 passed (có phần giao với bộ trên).
  Ca mới chứng minh: chỉ xác nhận core chưa đủ; gán phí 0 vào thực nhận bị chặn;
  liên kết gốc + xác nhận không thu phí hợp lệ → confirm 200 → report 200;
  report.input_hash khớp confirmed.hash, không thêm khoản thu giả.
- Frontend: 55 passed, bao gồm từ trạng thái hai khoản bị chặn tới liên kết báo cáo;
  checkbox cuối trang phải được tích lại sau khi đổi quyết định.
- Production build, Ruff và 5 quy tắc import-linter đạt.
- Kiểm thử dùng fixture/fake hoặc mock UI, không gọi API AI và không tiêu quota.
  Chưa chứng minh một lần gọi Vision thật mới hoặc mọi hợp đồng đều trích xuất đúng.

## Thao tác kiểm thử

1. Chạy backend/frontend bản mới, tải lại UI. Nếu backend khởi động lại hoặc phiên
   hết hạn, tải lại tài liệu; dữ liệu phiên không tồn tại qua restart.
2. Xác nhận các trường chính. Trong Số tiền chưa được giải thích, đối chiếu u1
   rồi chọn Liên kết với Gốc ghi giấy; nếu dùng select, chọn cả cách xử lý và trường.
3. Đối chiếu u2 rồi chọn Tôi xác nhận khoản này bằng 0, không phải trả.
   Có thể dùng Không phải tiền phải trả và tự nhập lý do thay thế.
4. Chờ cả hai khoản hiện Đã xử lý; hoàn thành các mục pending khác nếu có.
5. Tích Tôi đã kiểm tra… sau cùng, bấm Xác nhận dữ liệu, rồi mở liên kết báo cáo.
