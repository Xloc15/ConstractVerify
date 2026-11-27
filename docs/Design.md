# Scan và Confirm — thiết kế MVP của Hưng

- Mobile-first: một cột ở màn nhỏ, hai cột cho trường số ở màn rộng.
- Màu xanh đậm cho thao tác chính; nền trắng; vàng cho cần xác nhận; đỏ cho lỗi nhập.
- Scan: chọn camera hoặc file, thứ tự file, loại bên cho vay, đồng ý gửi ảnh tới AI.
- Confirm: số liệu + câu gốc, lịch trả, dữ kiện phí, khoản chưa giải thích; không hiện
  số confidence như độ chắc chắn pháp lý. Confidence thấp chỉ làm nổi trường cần đọc lại.
- `bbox=null`: bằng chứng trên văn bản, không vẽ bounding box giả lên ảnh.
- Trường đã sửa vẫn giữ original_status phía backend. Chỉ người dùng quyết định
  dữ kiện, rule_engine quyết định khoản nào là chi phí vay.
- Đang tải / lỗi / thiếu kết quả / ngoài phạm vi / đã xác nhận được hiển thị riêng.
- Mọi chỉnh sửa xóa xác nhận trước đó; thông báo giá trị suy ra cần thao tác riêng.
- UI không tính lãi hoặc kết luận pháp luật. Không hiển thị kết luận khi chỉ có
  kết quả Confirm. ReportScreen và màu kết luận toàn hệ thống thuộc phần Lộc.
- Các khóa câu chữ của Hưng nằm trong scan.* và confirm.* của i18n/vi.ts.
- Cần nhóm review thiết kế và test camera trên điện thoại thật trước nghiệm thu.
